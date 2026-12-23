from collections.abc import AsyncGenerator
from typing import Any, cast
from unittest.mock import MagicMock, patch

import pytest
from openai import Omit
from pydantic import BaseModel

from toolbox.llm import Message, OpenRouterClient
from toolbox.llm.open_router import PromptCacheTtl

from .helpers import (
    FAKE_API_KEY,
    FAKE_MODEL,
    make_cacheable_messages,
    make_http_mock_openai_client,
    make_mock_openai_client,
    make_mock_stream,
    make_structured_response,
    make_unstructured_response,
)


class Capital(BaseModel):
    city: str
    country: str


def _response_body(text: str, *, cost_usd: float) -> dict[str, Any]:
    body = make_unstructured_response(text).model_dump(mode="json")
    body["usage"]["cost"] = cost_usd
    return body


class TestCost:
    async def test_returns_the_cost_openrouter_reports(self) -> None:
        body = _response_body("Hello!", cost_usd=0.0123)
        async with make_http_mock_openai_client(OpenRouterClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cost_usd == 0.0123

    async def test_returns_the_cost_when_a_token_count_is_null(self) -> None:
        body = _response_body("Hello!", cost_usd=0.0123)
        body["usage"]["input_tokens_details"]["cached_tokens"] = None
        async with make_http_mock_openai_client(OpenRouterClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cost_usd == 0.0123

    async def test_returns_no_cost_when_the_provider_omits_it(self) -> None:
        body = make_unstructured_response("Hello!").model_dump(mode="json")
        async with make_http_mock_openai_client(OpenRouterClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cost_usd is None

    async def test_returns_the_cost_of_a_structured_response(self) -> None:
        capital = Capital(city="Paris", country="France")
        body = _response_body(capital.model_dump_json(), cost_usd=0.0123)
        async with make_http_mock_openai_client(OpenRouterClient, [body]) as client:
            result = await client.generate_structured(
                [Message(role="user", content="What is the capital of France?")],
                Capital,
            )

            assert result.value == capital
            assert result.usage is not None
            assert result.usage.cost_usd == 0.0123


class TestPromptCache:
    async def test_asks_for_no_caching_by_default(self) -> None:
        response = make_unstructured_response("Hello!")
        async with make_mock_openai_client(OpenRouterClient, [response]) as client:
            await client.generate([Message(role="user", content="Hi")])

            mock_stream = cast(MagicMock, client._client.responses.stream)
            assert mock_stream.call_args.kwargs["extra_body"] is None

    async def test_asks_for_the_prompt_to_be_cached(self) -> None:
        async with OpenRouterClient(
            api_key=FAKE_API_KEY,
            model=FAKE_MODEL,
            rate_limit_rps=10.0,
            prompt_cache_ttl="1h",
        ) as client:
            mock_stream = make_mock_stream([make_unstructured_response("Hello!")])
            with patch.object(client._client.responses, "stream", mock_stream):
                await client.generate([Message(role="user", content="Hi")])

            assert mock_stream.call_args.kwargs["extra_body"] == {
                "cache_control": {"type": "ephemeral", "ttl": "1h"}
            }

    async def test_asks_for_a_structured_prompt_to_be_cached(self) -> None:
        capital = Capital(city="Paris", country="France")
        async with OpenRouterClient(
            api_key=FAKE_API_KEY,
            model=FAKE_MODEL,
            rate_limit_rps=10.0,
            prompt_cache_ttl="5m",
        ) as client:
            mock_stream = make_mock_stream([make_structured_response(capital)])
            with patch.object(client._client.responses, "stream", mock_stream):
                await client.generate_structured(
                    [Message(role="user", content="What is the capital of France?")],
                    Capital,
                )

            assert mock_stream.call_args.kwargs["extra_body"] == {
                "cache_control": {"type": "ephemeral", "ttl": "5m"}
            }


class TestPromptCacheKey:
    @pytest.fixture
    async def caching_client(self) -> AsyncGenerator[OpenRouterClient]:
        async with OpenRouterClient(
            api_key=FAKE_API_KEY,
            model=FAKE_MODEL,
            rate_limit_rps=10.0,
            prompt_cache_ttl="1h",
        ) as client:
            response = make_unstructured_response("Hello!")
            mock_stream = make_mock_stream([response, response])
            with patch.object(client._client.responses, "stream", mock_stream):
                yield client

    async def test_sends_no_key_by_default(self) -> None:
        response = make_unstructured_response("Hello!")
        async with make_mock_openai_client(OpenRouterClient, [response]) as client:
            await client.generate([Message(role="user", content="Hi")])

            mock_stream = cast(MagicMock, client._client.responses.stream)
            assert isinstance(mock_stream.call_args.kwargs["prompt_cache_key"], Omit)

    async def test_gives_every_turn_of_a_conversation_the_same_key(
        self,
        caching_client: OpenRouterClient,
    ) -> None:
        first_turn = [
            Message(role="system", content="Translate into English."),
            Message(role="user", content="Bonjour"),
        ]
        second_turn = [
            *first_turn,
            Message(role="assistant", content="Hello"),
            Message(role="user", content="Merci"),
        ]
        await caching_client.generate(first_turn)
        await caching_client.generate(second_turn)

        mock_stream = cast(MagicMock, caching_client._client.responses.stream)
        keys = [call.kwargs["prompt_cache_key"] for call in mock_stream.call_args_list]
        assert isinstance(keys[0], str)
        assert keys[0] == keys[1]

    async def test_gives_conversations_with_different_openings_different_keys(
        self,
        caching_client: OpenRouterClient,
    ) -> None:
        system = Message(role="system", content="Translate into English.")
        await caching_client.generate([system, Message(role="user", content="Bonjour")])
        await caching_client.generate([system, Message(role="user", content="Merci")])

        mock_stream = cast(MagicMock, caching_client._client.responses.stream)
        keys = [call.kwargs["prompt_cache_key"] for call in mock_stream.call_args_list]
        assert keys[0] != keys[1]


@pytest.mark.network
class TestGenerateNetwork:
    @pytest.fixture
    def client(self) -> OpenRouterClient:
        return OpenRouterClient(
            model="openai/gpt-6-luna",
            rate_limit_rps=1,
        )

    async def test_generate(self, client: OpenRouterClient) -> None:
        async with client:
            result = await client.generate(
                [Message(role="user", content="Say hello in one word.")],
            )

        assert "hello" in result.text.lower()
        assert result.model
        assert result.usage is not None
        assert result.usage.cost_usd is not None
        assert result.usage.cost_usd > 0

    async def test_generate_structured(self, client: OpenRouterClient) -> None:
        async with client:
            result = await client.generate_structured(
                [Message(role="user", content="What is the capital of France?")],
                schema=Capital,
            )

        assert result.value.city.lower() == "paris"
        assert result.value.country.lower() == "france"
        assert result.usage is not None
        assert result.usage.cost_usd is not None
        assert result.usage.cost_usd > 0


@pytest.mark.network
class TestPromptCacheNetwork:
    @pytest.mark.parametrize("ttl", ["5m", "1h"])
    async def test_anthropic_writes_the_cache_then_reads_it(
        self,
        ttl: PromptCacheTtl,
    ) -> None:
        messages = make_cacheable_messages()
        async with OpenRouterClient(
            model="anthropic/claude-haiku-5.5",
            rate_limit_rps=1,
            prompt_cache_ttl=ttl,
        ) as client:
            first = await client.generate(messages)
            second = await client.generate(messages)

        assert first.usage is not None
        assert first.usage.cache_write_tokens is not None
        assert first.usage.cache_write_tokens > 0
        assert first.usage.input_tokens >= first.usage.cache_write_tokens
        assert second.usage is not None
        assert second.usage.cache_read_tokens is not None
        assert second.usage.cache_read_tokens > 0
        assert second.usage.input_tokens >= second.usage.cache_read_tokens

    @pytest.mark.parametrize(
        "model",
        ["openai/gpt-6-luna", "google/gemini-3.8-flash", "deepseek/deepseek-v4-flash"],
    )
    async def test_reports_cache_reads(self, model: str) -> None:
        messages = make_cacheable_messages()
        async with OpenRouterClient(model=model, rate_limit_rps=1) as client:
            await client.generate(messages)
            result = await client.generate(messages)

        assert result.usage is not None
        assert result.usage.cache_read_tokens is not None
        assert result.usage.input_tokens >= result.usage.cache_read_tokens
