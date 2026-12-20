from typing import Any, cast
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import BaseModel

from toolbox.llm import Message, OpenRouterClient

from .helpers import (
    FAKE_API_KEY,
    FAKE_MODEL,
    make_http_mock_openai_client,
    make_mock_openai_client,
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

            mock_create = cast(AsyncMock, client._client.responses.create)
            assert mock_create.call_args.kwargs["extra_body"] is None

    async def test_asks_for_the_prompt_to_be_cached(self) -> None:
        async with OpenRouterClient(
            api_key=FAKE_API_KEY,
            model=FAKE_MODEL,
            rate_limit_rps=10.0,
            prompt_cache_ttl="1h",
        ) as client:
            mock_create = AsyncMock(return_value=make_unstructured_response("Hello!"))
            with patch.object(client._client.responses, "create", mock_create):
                await client.generate([Message(role="user", content="Hi")])

            assert mock_create.call_args.kwargs["extra_body"] == {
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
            mock_parse = AsyncMock(return_value=make_structured_response(capital))
            with patch.object(client._client.responses, "parse", mock_parse):
                await client.generate_structured(
                    [Message(role="user", content="What is the capital of France?")],
                    Capital,
                )

            assert mock_parse.call_args.kwargs["extra_body"] == {
                "cache_control": {"type": "ephemeral", "ttl": "5m"}
            }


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
