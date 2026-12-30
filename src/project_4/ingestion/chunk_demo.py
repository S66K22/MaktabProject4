"""Write a small teaching example, kept separate from the real corpus."""

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from project_4.ingestion.chunks import Page, split_page

ROOT = Path(__file__).resolve().parents[3]
TEXT = """# راهنمای فروشگاه
## امنیت
دوربین باید ورودی فروشگاه را پوشش دهد.
کلید یدکی را در محل امن نگه دارید.
## فاکتور
وزن و عیار کالا را در فاکتور بنویسید.
نسخه دوم را بایگانی کنید.
"""


def example():
    page = Page(
        document_id="demo-1",
        source_id="demo",
        source_uri="urn:example:shop",
        source_title="راهنمای فروشگاه",
        source_type="markdown",
        publisher="Project 4 demo",
        permission_status="synthetic",
        language="fa",
        retrieved_at="2026-12-30T18:00:00Z",
        document_hash=hashlib.sha256(TEXT.encode()).hexdigest(),
    )
    return split_page(TEXT, page, "fixed", 80, 12) + split_page(
        TEXT, page, "structure", 80
    )


if __name__ == "__main__":
    schema = json.loads((ROOT / "docs/CHUNK_METADATA_SCHEMA.json").read_bytes())
    validator = Draft202012Validator(schema)
    lines = []
    for chunk in example():
        validator.validate(chunk.model_dump(mode="json"))
        lines.append(chunk.model_dump_json())
        print(chunk.chunker, chunk.start_char, chunk.end_char, chunk.overlap_chars)
    path = ROOT / "data/processed/chunks.sample.jsonl"
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf8")
