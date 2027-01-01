"""Split one reviewed page at a time. Offsets refer to the original page text."""

import hashlib
import json
import re
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid", str_min_length=1)

    document_id: str
    source_id: str
    source_uri: str
    source_title: str
    source_type: str
    publisher: str
    permission_status: Literal["approved", "synthetic"]
    language: str
    retrieved_at: AwareDatetime
    document_hash: str = Field(pattern="^[a-f0-9]{64}$")
    published_at: AwareDatetime | None = None
    page: int | None = Field(default=None, ge=1)
    content_kind: str = "text"
    table_id: str | None = None
    table_caption: str | None = None
    table_headers: list[str] | None = None
    ocr_method: str | None = None
    ocr_quality: str | None = None


class Chunk(Page):
    chunk_id: str
    text: str
    section_path: list[str]
    chunk_index: int = Field(ge=0)
    chunker: Literal["fixed", "structure"]
    chunker_version: Literal["1", "2"]
    size_limit: int = Field(gt=0)
    chunk_size_chars: int = Field(gt=0)
    overlap_chars: int = Field(ge=0)
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)


def sections(text):
    """Track Markdown headings and their parents."""
    headings = {}
    start = 0
    last_end = 0
    pattern = r"^(?:(#{1,6})[ \t]+([^\n]+)|((?:ماده|بند)[ \t]+[۰-۹0-9]+[^\n]*))"
    for match in re.finditer(pattern, text, re.MULTILINE):
        if text[last_end : match.start()].strip():
            yield start, match.start(), list(headings.values())
            start = match.start()
        level = len(match[1]) if match[1] else (2 if match[3].startswith("ماده") else 3)
        headings = {k: v for k, v in headings.items() if k < level}
        headings[level] = (match[2] or match[3]).strip()
        last_end = match.end()
    yield start, len(text), list(headings.values())


def split_page(text: str, page: Page, method: str, size=1000, overlap=0):
    if method not in ("fixed", "structure"):
        raise ValueError("Choose fixed or structure.")
    if not 0 <= overlap < size or (method == "structure" and overlap):
        raise ValueError("Overlap must be smaller than size and zero for structure.")

    spans = sections(text) if method == "structure" else [(0, len(text), [])]
    chunks = []
    version = "2" if method == "structure" else "1"
    for start, stop, path in spans:
        while start < stop:
            end = min(start + size, stop)
            if method == "structure" and end < stop:
                # Prefer complete lines, then words. A long word still has a hard limit.
                for separator in ("\n", " "):
                    cut = text.rfind(separator, start, end)
                    if cut >= start and text[start:cut].strip():
                        if (
                            separator == "\n"
                            and page.content_kind != "table"
                            and (
                                cut - start < size * 0.4
                                or all(
                                    line.startswith("#")
                                    for line in text[start:cut].splitlines()
                                    if line.strip()
                                )
                            )
                        ):
                            continue
                        end = cut + 1
                        break
            body = text[start:end]
            if body.strip():
                identity = [
                    page.source_id,
                    page.document_id,
                    page.document_hash,
                    page.page,
                    page.table_id,
                    method,
                    version,
                    size,
                    overlap,
                    start,
                    end,
                    body,
                ]
                key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
                chunks.append(
                    Chunk(
                        **page.model_dump(),
                        chunk_id=key,
                        text=body,
                        section_path=path,
                        chunk_index=len(chunks),
                        chunker=method,
                        chunker_version=version,
                        size_limit=size,
                        chunk_size_chars=len(body),
                        start_char=start,
                        end_char=end,
                        overlap_chars=max(0, chunks[-1].end_char - start)
                        if chunks
                        else 0,
                    )
                )
            if end == stop:
                break
            start = end - overlap
    return chunks
