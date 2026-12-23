import json
import uuid
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from typing import Any, Self, cast
from unittest.mock import MagicMock, patch

import httpx2
from openai import AsyncOpenAI
from openai.types.responses import (
    ParsedResponse,
    ParsedResponseOutputMessage,
    ParsedResponseOutputText,
    Response,
    ResponseOutputMessage,
    ResponseOutputText,
)
from openai.types.responses.response_usage import (
    InputTokensDetails,
    OutputTokensDetails,
    ResponseUsage,
)
from pydantic import BaseModel
from tenacity import Retrying, wait_none

from toolbox.llm.data_types import Message
from toolbox.llm.openai import OpenAIClient

FAKE_API_KEY = "sk-fake-key"
FAKE_MODEL = "test-model"


def make_cacheable_messages() -> list[Message]:
    # Construct a system prompt long enough for any provider to cache. Make it
    # unique to avoid unexpected cache hits.
    repeat_count = 400
    facts = "\n".join(f"Fact {i}: {i} squared is {i * i}." for i in range(repeat_count))
    return [
        Message(role="system", content=f"Test run {uuid.uuid4()}.\n{facts}"),
        Message(role="user", content="Reply with the word OK."),
    ]


def make_unstructured_response(
    content: str,
    *,
    input_tokens: int = 10,
    output_tokens: int = 20,
) -> Response:
    return Response(
        id="fake-response",
        created_at=0.0,
        model=FAKE_MODEL,
        object="response",
        output=[
            ResponseOutputMessage(
                id="fake-message",
                content=[
                    ResponseOutputText(annotations=[], text=content, type="output_text")
                ],
                role="assistant",
                status="completed",
                type="message",
            ),
        ],
        parallel_tool_calls=False,
        tool_choice="none",
        tools=[],
        usage=ResponseUsage(
            input_tokens=input_tokens,
            input_tokens_details=InputTokensDetails(
                cached_tokens=0,
                cache_write_tokens=0,
            ),
            output_tokens=output_tokens,
            output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
            total_tokens=input_tokens + output_tokens,
        ),
    )


def make_structured_response[T: BaseModel](
    response: T,
    *,
    input_tokens: int = 10,
    output_tokens: int = 20,
) -> ParsedResponse[T]:
    return ParsedResponse(
        id="fake-response",
        created_at=0.0,
        model=FAKE_MODEL,
        object="response",
        output=[
            ParsedResponseOutputMessage(
                id="fake-message",
                content=[
                    ParsedResponseOutputText(
                        annotations=[],
                        parsed=response,
                        text=response.model_dump_json(),
                        type="output_text",
                    ),
                ],
                role="assistant",
                status="completed",
                type="message",
            ),
        ],
        parallel_tool_calls=False,
        tool_choice="none",
        tools=[],
        usage=ResponseUsage(
            input_tokens=input_tokens,
            input_tokens_details=InputTokensDetails(
                cached_tokens=0,
                cache_write_tokens=0,
            ),
            output_tokens=output_tokens,
            output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
            total_tokens=input_tokens + output_tokens,
        ),
    )


class _FakeStream:
    _outcome: Response | Exception

    def __init__(self, outcome: Response | Exception) -> None:
        self._outcome = outcome

    def __aiter__(self) -> Self:
        return self

    async def __anext__(self) -> object:
        raise StopAsyncIteration

    async def get_final_response(self) -> Response:
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


@asynccontextmanager
async def _open_fake_stream(
    outcome: Response | Exception,
) -> AsyncGenerator[_FakeStream]:
    yield _FakeStream(outcome)


def make_mock_stream(responses: Sequence[Response | Exception]) -> MagicMock:
    return MagicMock(side_effect=[_open_fake_stream(outcome) for outcome in responses])


@asynccontextmanager
async def make_mock_openai_client[C: OpenAIClient](
    client_type: type[C],
    responses: Sequence[Response | Exception],
) -> AsyncGenerator[C]:
    async with client_type(
        api_key=FAKE_API_KEY,
        model=FAKE_MODEL,
        rate_limit_rps=10.0,
    ) as client:
        with patch.object(
            client._client.responses,
            "stream",
            make_mock_stream(responses),
        ):
            _disable_retry_waits(client)
            yield client


def _disable_retry_waits(client: OpenAIClient) -> None:
    for method_name in ("generate", "generate_structured"):
        method = getattr(client, method_name)
        retry = cast(Retrying, method.retry)
        retry.wait = wait_none()


def _as_server_sent_events(response_body: dict[str, Any]) -> bytes:
    status = response_body["status"]
    final_type = (
        f"response.{status}"
        if status in ("incomplete", "failed")
        else "response.completed"
    )
    events: list[dict[str, Any]] = [
        {
            "type": "response.created",
            "sequence_number": 0,
            "response": {**response_body, "output": [], "status": "in_progress"},
        },
        {
            "type": final_type,
            "sequence_number": 1,
            "response": response_body,
        },
    ]
    return "".join(
        f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events
    ).encode()


@asynccontextmanager
async def make_http_mock_openai_client[C: OpenAIClient](
    client_type: type[C],
    response_bodies: Sequence[dict[str, Any]],
) -> AsyncGenerator[C]:
    remaining_bodies = iter(response_bodies)

    def respond(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_as_server_sent_events(next(remaining_bodies)),
        )

    async with (
        client_type(
            api_key=FAKE_API_KEY,
            model=FAKE_MODEL,
            rate_limit_rps=10.0,
        ) as client,
        AsyncOpenAI(
            api_key=FAKE_API_KEY,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(respond)),
        ) as mocked_api,
    ):
        with patch.object(client, "_client", mocked_api):
            _disable_retry_waits(client)
            yield client
