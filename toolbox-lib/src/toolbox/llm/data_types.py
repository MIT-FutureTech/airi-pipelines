from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field


class ToolboxLLMError(Exception):
    pass


class ToolboxLLMInvalidResponseError(ToolboxLLMError):
    pass


ReasoningEffort = Literal["none", "minimal", "low", "medium", "high", "xhigh"]


class PdfFile(
    BaseModel,
    frozen=True,
    ser_json_bytes="base64",
    val_json_bytes="base64",
):
    filename: str
    content: bytes = Field(repr=False)


class Message(BaseModel, frozen=True):
    role: Literal["user", "assistant", "system"]
    content: str
    files: tuple[PdfFile, ...] = ()


class TokenUsage(BaseModel, frozen=True):
    input_tokens: int = Field(
        default=...,
        description="Includes cache_read_tokens and cache_write_tokens",
    )
    output_tokens: int
    cost_usd: float | None = None
    cache_read_tokens: int | None = None
    cache_write_tokens: int | None = None


class TextResult(BaseModel, frozen=True):
    text: str
    model: str
    usage: TokenUsage | None


class StructuredResult[T: BaseModel](BaseModel, frozen=True):
    value: T
    model: str
    usage: TokenUsage | None


Messages = Sequence[Message]
