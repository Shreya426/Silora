from typing import Literal

from pydantic import BaseModel, Field


class Block(BaseModel):
    text: str = Field(max_length=16384)
    box: tuple[float, float, float, float] | None = None
    cells: list[str] = Field(default_factory=list, max_length=100)
    source_row: int | None = Field(default=None, gt=0)


class ParsedPage(BaseModel):
    ocr_seconds: float | None = Field(default=None, ge=0, le=1800)
    engine_version: str | None = Field(default=None, max_length=100)
    method: Literal["docling_parse", "tesseract", "csv"]
    blocks: list[Block] = Field(max_length=10000)


class ParsedDocument(BaseModel):
    pages: list[ParsedPage] = Field(min_length=1, max_length=500)


class ProcessingFailure(Exception):
    def __init__(self, code: str, *, retry: bool = False):
        self.code = code
        self.retry = retry
        super().__init__(code)
