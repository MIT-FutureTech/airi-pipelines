import base64
import hashlib
import json
import logging
from collections.abc import Sequence
from types import TracebackType
from typing import Self, TypeVar, override

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    Omit,
    RateLimitError,
    omit,
)
from openai.lib.streaming.responses import AsyncResponseStream
from openai.types.responses import (
    EasyInputMessageParam,
    ParsedResponse,
    ResponseInputFileParam,
    ResponseInputMessageContentListParam,
    ResponseInputParam,
    ResponseInputTextParam,
    ResponseUsage,
)
from openai.types.shared_params import Reasoning
from pydantic import BaseModel, ValidationError
from tenacity import (
    after_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from toolbox.llm.client import LLMClient
from toolbox.llm.data_types import (
    Message,
    PdfFile,
    ReasoningEffort,
    StructuredResult,
    TextResult,
    TokenUsage,
    ToolboxLLMInvalidResponseError,
)
from toolbox.rate_limit import RateLimiter

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_RETRYABLE_EXCEPTIONS = (
    APIConnectionError,
    APITimeoutError,
    RateLimitError,
    ToolboxLLMInvalidResponseError,
)
_GENERATION_RETRY_CONFIG = retry(
    retry=retry_if_exception_type(_RETRYABLE_EXCEPTIONS),
    wait=wait_exponential(multiplier=1, max=30),
    stop=stop_after_attempt(5),
    after=after_log(logger, logging.INFO),
    reraise=True,
)


class OpenAIClient(LLMClient):
    """LLM client using the OpenAI library.

    Works with OpenAI directly and with OpenAI-compatible APIs like OpenRouter by
    setting a custom base_url.

    Usage:

        async with OpenAIClient(model="gpt-4o", rate_limit_rps=10) as client:
            result = await client.generate([Message(role="user", content="Hi")])
    """

    _model: str
    _temperature: float | None
    _reasoning_effort: ReasoningEffort | None
    _output_token_limit: int | None
    _client: AsyncOpenAI
    _rate_limiter: RateLimiter

    def __init__(
        self,
        *,
        model: str,
        rate_limit_rps: float,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
        temperature: float | None = None,
        reasoning_effort: ReasoningEffort | None = None,
        output_token_limit: int | None = None,
    ) -> None:
        self._model = model
        self._temperature = temperature
        self._reasoning_effort = reasoning_effort
        self._output_token_limit = output_token_limit
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
        )
        self._rate_limiter = RateLimiter(rate_limit_rps)

    @override
    @_GENERATION_RETRY_CONFIG
    async def generate(
        self,
        messages: Sequence[Message],
    ) -> TextResult:
        if self._rate_limiter:
            await self._rate_limiter.acquire()

        async with self._client.responses.stream(
            input=_to_api_messages(messages),
            model=self._model,
            temperature=self._temperature,
            reasoning=_to_api_reasoning(self._reasoning_effort),
            max_output_tokens=self._output_token_limit,
            text={"format": {"type": "text"}},
            prompt_cache_key=self._prompt_cache_key(messages),
            extra_body=self._extra_body(),
        ) as stream:
            response = await self._final_response(stream)
        return TextResult(
            text=response.output_text,
            model=response.model,
            usage=self._extract_usage(response.usage),
        )

    @override
    @_GENERATION_RETRY_CONFIG
    async def generate_structured(
        self,
        messages: Sequence[Message],
        schema: type[T],
    ) -> StructuredResult[T]:
        if self._rate_limiter:
            await self._rate_limiter.acquire()

        try:
            async with self._client.responses.stream(
                input=_to_api_messages(messages),
                model=self._model,
                temperature=self._temperature,
                reasoning=_to_api_reasoning(self._reasoning_effort),
                max_output_tokens=self._output_token_limit,
                text_format=schema,
                prompt_cache_key=self._prompt_cache_key(messages),
                extra_body=self._extra_body(),
            ) as stream:
                response = await self._final_response(stream)
        except ValidationError as error:
            raise ToolboxLLMInvalidResponseError(
                f"Response from {self._model} does not match {schema.__name__}"
            ) from error
        if (value := response.output_parsed) is None:
            serialized_messages = json.dumps(
                [msg.model_dump_json() for msg in messages],
                indent=2,
            )
            logger.debug(
                f"No response from {self._model}: messages={serialized_messages}",
            )
            logger.info(
                f"Could not parse response from {self._model}: {response.model_dump_json(indent=2)}"
            )
            raise ToolboxLLMInvalidResponseError("LLM did not generate response")
        return StructuredResult[T](
            value=value,
            model=response.model,
            usage=self._extract_usage(response.usage),
        )

    @override
    async def close(self) -> None:
        await self._client.close()

    @override
    async def __aenter__(self) -> Self:
        return self

    @override
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def _final_response[F](
        self,
        stream: AsyncResponseStream[F],
    ) -> ParsedResponse[F]:
        async for event in stream:
            if event.type == "response.incomplete":
                raise ToolboxLLMInvalidResponseError(
                    f"Response from {self._model} is incomplete: {event.response.incomplete_details}"
                )
            if event.type == "response.failed":
                raise ToolboxLLMInvalidResponseError(
                    f"Response from {self._model} failed: {event.response.error}"
                )
        return await stream.get_final_response()

    def _extra_body(self) -> dict[str, object] | None:
        return None

    def _uses_prompt_cache_key(self) -> bool:
        return False

    def _prompt_cache_key(self, messages: Sequence[Message]) -> str | Omit:
        if not self._uses_prompt_cache_key():
            return omit
        system = next((m.content for m in messages if m.role == "system"), "")
        first = next((m.content for m in messages if m.role != "system"), "")
        return hashlib.sha256(json.dumps([system, first]).encode()).hexdigest()

    def _extract_usage(self, usage: ResponseUsage | None) -> TokenUsage | None:
        if usage is None:
            return None
        return TokenUsage(
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=usage.input_tokens_details.cached_tokens,
            cache_write_tokens=usage.input_tokens_details.cache_write_tokens,
        )


def _to_api_messages(messages: Sequence[Message]) -> ResponseInputParam:
    return [
        EasyInputMessageParam(
            {
                "role": m.role,
                "content": _to_api_content(m),
                "type": "message",
            },
        )
        for m in messages
    ]


def _to_api_content(message: Message) -> str | ResponseInputMessageContentListParam:
    if not message.files:
        return message.content
    return [
        ResponseInputTextParam(type="input_text", text=message.content),
        *(_to_api_file(file) for file in message.files),
    ]


def _to_api_file(file: PdfFile) -> ResponseInputFileParam:
    data = base64.b64encode(file.content).decode("ascii")
    return ResponseInputFileParam(
        type="input_file",
        filename=file.filename,
        file_data=f"data:application/pdf;base64,{data}",
    )


def _to_api_reasoning(effort: ReasoningEffort | None) -> Reasoning | Omit:
    if effort is None:
        return omit
    return Reasoning(effort=effort)
