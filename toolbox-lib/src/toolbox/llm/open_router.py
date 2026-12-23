import os
from typing import Literal, override

from openai.types.responses import ResponseUsage

from toolbox.llm.data_types import ReasoningEffort, TokenUsage
from toolbox.llm.openai import OpenAIClient

OPEN_ROUTER_BASE_URL = "https://openrouter.ai/api/v1"

PromptCacheTtl = Literal["5m", "1h"]


class OpenRouterClient(OpenAIClient):
    """LLM client for talking to OpenRouter.

    Usage:

        async with OpenRouterClient(
            model="deepseek/deepseek-r1",
            rate_limit_rps=10,
        ) as client:
            result = await client.generate([Message(role="user", content="Hi")])
    """

    _prompt_cache_ttl: PromptCacheTtl | None

    def __init__(
        self,
        *,
        model: str,
        rate_limit_rps: float,
        api_key: str | None = None,
        base_url: str | None = OPEN_ROUTER_BASE_URL,
        timeout: float = 60.0,
        temperature: float | None = None,
        reasoning_effort: ReasoningEffort | None = None,
        output_token_limit: int | None = None,
        prompt_cache_ttl: PromptCacheTtl | None = None,
    ) -> None:
        if api_key is None:
            api_key = os.environ["OPENROUTER_API_KEY"]
        super().__init__(
            model=model,
            rate_limit_rps=rate_limit_rps,
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
            output_token_limit=output_token_limit,
        )
        self._prompt_cache_ttl = prompt_cache_ttl

    @override
    def _extra_body(self) -> dict[str, object] | None:
        if self._prompt_cache_ttl is None:
            return None
        return {"cache_control": {"type": "ephemeral", "ttl": self._prompt_cache_ttl}}

    @override
    def _uses_prompt_cache_key(self) -> bool:
        return self._prompt_cache_ttl is not None

    @override
    def _extract_usage(self, usage: ResponseUsage | None) -> TokenUsage | None:
        token_usage = super()._extract_usage(usage)
        if token_usage is None:
            return None
        # OpenRouter's API adds a `cost` field. OpenAI's SDK keeps it as an
        # undeclared extra field.
        return TokenUsage.model_validate(
            token_usage.model_dump() | {"cost_usd": getattr(usage, "cost", None)}
        )
