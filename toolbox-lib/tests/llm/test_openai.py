from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from httpx2 import Request, Response
from openai import Omit, RateLimitError
from pydantic import BaseModel, ValidationError

from toolbox.llm import (
    Message,
    OpenAIClient,
    PdfFile,
    ToolboxLLMInvalidResponseError,
)

from .helpers import (
    FAKE_MODEL,
    make_http_mock_openai_client,
    make_mock_openai_client,
    make_structured_response,
    make_unstructured_response,
)


class Sentiment(BaseModel):
    label: str
    score: float


SENTIMENT_RESPONSE = Sentiment(label="positive", score=0.95)
TRUNCATED_RESPONSE_ERROR = ValidationError.from_exception_data(
    "Sentiment",
    [
        {
            "type": "json_invalid",
            "loc": (),
            "input": '{"label": "pos',
            "ctx": {"error": "EOF while parsing a string"},
        }
    ],
)


class TestGenerate:
    async def test_returns_text_result(self) -> None:
        response = make_unstructured_response("Hello!", input_tokens=5, output_tokens=2)
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            result = await client.generate(
                [Message(role="user", content="Hi")],
            )

            assert result.text == "Hello!"
            assert result.model == FAKE_MODEL
            assert result.usage is not None
            assert result.usage.input_tokens == 5
            assert result.usage.output_tokens == 2

    async def test_passes_temperature_and_max_tokens(self) -> None:
        response = make_unstructured_response("ok")
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            client._temperature = 0.5
            client._output_token_limit = 200
            await client.generate([Message(role="user", content="test")])

            mock_create = cast(AsyncMock, client._client.responses.create)
            call_kwargs = mock_create.call_args.kwargs
            assert call_kwargs["temperature"] == 0.5
            assert call_kwargs["max_output_tokens"] == 200

    async def test_passes_reasoning_effort(self) -> None:
        response = make_unstructured_response("ok")
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            client._reasoning_effort = "medium"
            await client.generate([Message(role="user", content="test")])

            mock_create = cast(AsyncMock, client._client.responses.create)
            assert mock_create.call_args.kwargs["reasoning"] == {"effort": "medium"}

    async def test_omits_reasoning_by_default(self) -> None:
        response = make_unstructured_response("ok")
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            await client.generate([Message(role="user", content="test")])

            mock_create = cast(AsyncMock, client._client.responses.create)
            assert isinstance(mock_create.call_args.kwargs["reasoning"], Omit)

    async def test_handles_empty_text_string(self) -> None:
        response = make_unstructured_response("")
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            result = await client.generate(
                [Message(role="user", content="Hi")],
            )

            assert result.text == ""

    async def test_handles_empty_output_list(self) -> None:
        response = make_unstructured_response("")
        response.output = []
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            result = await client.generate(
                [Message(role="user", content="Hi")],
            )

            assert result.text == ""

    async def test_retries_on_rate_limit(self) -> None:
        error = RateLimitError(
            message="rate limited",
            response=Response(429, request=Request("GET", "https://fake")),
            body=None,
        )
        response = make_unstructured_response("ok")
        async with make_mock_openai_client(OpenAIClient, [error, response]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            mock_create = cast(AsyncMock, client._client.responses.create)
            assert result.text == "ok"
            assert mock_create.call_count == 2


class TestGenerateStructured:
    async def test_passes_temperature_and_max_tokens(self) -> None:
        response = make_structured_response(SENTIMENT_RESPONSE)
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            client._temperature = 0.5
            client._output_token_limit = 200
            await client.generate_structured(
                messages=[Message(role="user", content="test")],
                schema=Sentiment,
            )

            mock_create = cast(AsyncMock, client._client.responses.parse)
            call_kwargs = mock_create.call_args.kwargs
            assert call_kwargs["temperature"] == 0.5
            assert call_kwargs["max_output_tokens"] == 200

    async def test_passes_reasoning_effort(self) -> None:
        response = make_structured_response(SENTIMENT_RESPONSE)
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            client._reasoning_effort = "medium"
            await client.generate_structured(
                messages=[Message(role="user", content="test")],
                schema=Sentiment,
            )

            mock_parse = cast(AsyncMock, client._client.responses.parse)
            assert mock_parse.call_args.kwargs["reasoning"] == {"effort": "medium"}

    async def test_sends_json_schema_response_format(self) -> None:
        response = make_structured_response(SENTIMENT_RESPONSE)
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            await client.generate_structured(
                messages=[Message(role="user", content="test")],
                schema=Sentiment,
            )

            mock_create = cast(AsyncMock, client._client.responses.parse)
            assert mock_create.call_args.kwargs["text_format"] is Sentiment

    async def test_returns_parsed_model(self) -> None:
        response = make_structured_response(SENTIMENT_RESPONSE)
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            result = await client.generate_structured(
                [Message(role="user", content="I love this!")],
                Sentiment,
            )

            assert isinstance(result.value, Sentiment)
            assert result.value.label == "positive"
            assert result.value.score == 0.95
            assert result.model == FAKE_MODEL

    async def test_retries_if_parsed_response_is_none(self) -> None:
        response0 = make_structured_response(SENTIMENT_RESPONSE)
        output0 = response0.output[0]
        assert output0.type == "message"
        content0 = output0.content[0]
        assert content0.type == "output_text"
        content0.parsed = None
        response1 = make_structured_response(SENTIMENT_RESPONSE)

        async with make_mock_openai_client(
            OpenAIClient, [response0, response1]
        ) as client:
            result = await client.generate_structured(
                [Message(role="user", content="I love this!")],
                Sentiment,
            )

            assert isinstance(result.value, Sentiment)
            assert result.value.label == "positive"
            assert result.value.score == 0.95
            assert result.model == FAKE_MODEL
            mock_parse = cast(AsyncMock, client._client.responses.parse)
            assert mock_parse.call_count == 2

    async def test_retries_if_the_response_does_not_match_the_schema(self) -> None:
        response = make_structured_response(SENTIMENT_RESPONSE)
        async with make_mock_openai_client(
            OpenAIClient,
            [TRUNCATED_RESPONSE_ERROR, response],
        ) as client:
            result = await client.generate_structured(
                [Message(role="user", content="I love this!")],
                Sentiment,
            )

            assert result.value == SENTIMENT_RESPONSE
            mock_parse = cast(AsyncMock, client._client.responses.parse)
            assert mock_parse.call_count == 2

    async def test_raises_an_invalid_response_error_if_no_response_matches(
        self,
    ) -> None:
        async with make_mock_openai_client(
            OpenAIClient, [TRUNCATED_RESPONSE_ERROR] * 5
        ) as client:
            with pytest.raises(ToolboxLLMInvalidResponseError, match="Sentiment"):
                await client.generate_structured(
                    [Message(role="user", content="I love this!")],
                    Sentiment,
                )

            mock_parse = cast(AsyncMock, client._client.responses.parse)
            assert mock_parse.call_count == 5


def _openrouter_response_body(text: str, *, cost_usd: float) -> dict[str, Any]:
    body = make_unstructured_response(text).model_dump(mode="json")
    body["usage"]["cost"] = cost_usd
    return body


class TestCost:
    async def test_returns_the_cost_openrouter_reports(self) -> None:
        body = _openrouter_response_body("Hello!", cost_usd=0.0123)
        async with make_http_mock_openai_client(OpenAIClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cost_usd == 0.0123

    async def test_returns_the_cost_when_a_token_count_is_null(self) -> None:
        body = _openrouter_response_body("Hello!", cost_usd=0.0123)
        body["usage"]["input_tokens_details"]["cached_tokens"] = None
        async with make_http_mock_openai_client(OpenAIClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cost_usd == 0.0123

    async def test_returns_no_cost_when_the_provider_omits_it(self) -> None:
        body = make_unstructured_response("Hello!").model_dump(mode="json")
        async with make_http_mock_openai_client(OpenAIClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cost_usd is None

    async def test_returns_the_cost_of_a_structured_response(self) -> None:
        body = _openrouter_response_body(
            SENTIMENT_RESPONSE.model_dump_json(), cost_usd=0.0123
        )
        async with make_http_mock_openai_client(OpenAIClient, [body]) as client:
            result = await client.generate_structured(
                [Message(role="user", content="I love this!")],
                Sentiment,
            )

            assert result.value == SENTIMENT_RESPONSE
            assert result.usage is not None
            assert result.usage.cost_usd == 0.0123


class TestCacheTokens:
    async def test_returns_the_cache_reads_and_writes(self) -> None:
        body = make_unstructured_response("Hello!").model_dump(mode="json")
        body["usage"]["input_tokens_details"]["cached_tokens"] = 1200
        body["usage"]["input_tokens_details"]["cache_write_tokens"] = 300
        async with make_http_mock_openai_client(OpenAIClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cache_read_tokens == 1200
            assert result.usage.cache_write_tokens == 300

    async def test_returns_no_cache_counts_when_they_are_null(self) -> None:
        body = make_unstructured_response("Hello!").model_dump(mode="json")
        body["usage"]["input_tokens_details"]["cached_tokens"] = None
        body["usage"]["input_tokens_details"]["cache_write_tokens"] = None
        async with make_http_mock_openai_client(OpenAIClient, [body]) as client:
            result = await client.generate([Message(role="user", content="Hi")])

            assert result.usage is not None
            assert result.usage.cache_read_tokens is None
            assert result.usage.cache_write_tokens is None


class TestMessageContent:
    async def test_sends_a_message_without_files_as_text(self) -> None:
        response = make_unstructured_response("ok")
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            await client.generate([Message(role="user", content="Hi")])

            mock_create = cast(AsyncMock, client._client.responses.create)
            [message] = mock_create.call_args.kwargs["input"]
            assert message["content"] == "Hi"

    async def test_sends_pdf_files_after_the_text(self) -> None:
        response = make_structured_response(SENTIMENT_RESPONSE)
        files = (
            PdfFile(filename="first.pdf", content=b"%PDF-first"),
            PdfFile(filename="second.pdf", content=b"%PDF-second"),
        )
        async with make_mock_openai_client(OpenAIClient, [response]) as client:
            await client.generate_structured(
                [Message(role="user", content="Summarize these", files=files)],
                Sentiment,
            )

            mock_parse = cast(AsyncMock, client._client.responses.parse)
            [message] = mock_parse.call_args.kwargs["input"]
            assert message["content"] == [
                {"type": "input_text", "text": "Summarize these"},
                {
                    "type": "input_file",
                    "filename": "first.pdf",
                    "file_data": "data:application/pdf;base64,JVBERi1maXJzdA==",
                },
                {
                    "type": "input_file",
                    "filename": "second.pdf",
                    "file_data": "data:application/pdf;base64,JVBERi1zZWNvbmQ=",
                },
            ]

    async def test_retries_a_message_with_binary_file_content(self) -> None:
        unparsed = make_structured_response(SENTIMENT_RESPONSE)
        output = unparsed.output[0]
        assert output.type == "message"
        content = output.content[0]
        assert content.type == "output_text"
        content.parsed = None
        parsed = make_structured_response(SENTIMENT_RESPONSE)
        file = PdfFile(filename="scan.pdf", content=b"%PDF\xff\xfe")

        async with make_mock_openai_client(OpenAIClient, [unparsed, parsed]) as client:
            result = await client.generate_structured(
                [Message(role="user", content="Rate this", files=(file,))],
                Sentiment,
            )

            assert result.value == SENTIMENT_RESPONSE


class Capital(BaseModel):
    city: str
    country: str


@pytest.mark.network
class TestGenerateNetwork:
    @pytest.fixture
    def client(self) -> OpenAIClient:
        return OpenAIClient(model="gpt-6-luna", rate_limit_rps=1)

    async def test_generate(self, client: OpenAIClient) -> None:
        async with client:
            result = await client.generate(
                [Message(role="user", content="Say hello in one word.")],
            )

        assert "hello" in result.text.lower()
        assert result.model

    async def test_generate_structured(self, client: OpenAIClient) -> None:
        async with client:
            result = await client.generate_structured(
                [Message(role="user", content="What is the capital of France?")],
                schema=Capital,
            )

        assert result.value.city.lower() == "paris"
        assert result.value.country.lower() == "france"
