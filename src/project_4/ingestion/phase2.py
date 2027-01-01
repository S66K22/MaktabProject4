"""Local, reviewed files only. Each PDF table is a separate text block."""

import csv
import hashlib
import io
import json
import re
from pathlib import Path

import pdfplumber
from jsonschema import Draft202012Validator

from project_4.ingestion.chunks import Page, split_page

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = ROOT / "docs/CHUNK_METADATA_SCHEMA.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blocks(data, page):
    """Yield (metadata, text) with offsets relative to each extracted block."""
    if page.source_type != "pdf":
        text = data.decode("utf-8-sig")
        if not text.strip():
            raise ValueError("Empty text")
        yield page, text
        return

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for number, sheet in enumerate(pdf.pages, 1):
            meta = page.model_copy(update={"page": number})
            tables = sheet.find_tables()
            outside = sheet
            for index, table in enumerate(tables, 1):
                top = table.bbox[1]

                # Exclude table characters from the prose block.
                def in_prose(obj, box=table.bbox):
                    x0, y0, x1, y1 = box
                    return not (x0 <= obj["x0"] < x1 and y0 <= obj["top"] < y1)

                outside = outside.filter(in_prose)
                rows = [
                    [(v or "").replace("\n", " ").strip() for v in row]
                    for row in table.extract()
                ]
                if len(rows) < 2 or not all(rows[0]):
                    raise ValueError("Review table headers and merged cells")
                above = (
                    sheet.crop((0, max(0, top - 50), sheet.width, top)).extract_text()
                    if top > 0
                    else ""
                )
                caption = above.splitlines()[-1] if above else None
                if not re.match(r"^(Table\b|جدول)", caption or "", re.IGNORECASE):
                    caption = None
                fields = {
                    "content_kind": "table",
                    "table_id": f"p{number}-t{index}",
                    "table_headers": rows[0],
                    "table_caption": caption,
                }
                yield (
                    meta.model_copy(update=fields),
                    "\n".join(" | ".join(row) for row in rows[1:]),
                )
            text = outside.extract_text().strip()
            if text:
                yield meta, text
            elif not tables:
                raise ValueError(f"Page {number} needs reviewed OCR")


def search_text(chunk):
    """Include context in retrieval without changing evidence offsets."""
    return "\n".join(
        [
            *chunk.section_path,
            chunk.table_caption or "",
            " | ".join(chunk.table_headers or []),
            chunk.text,
        ]
    ).strip()


def check_approval(row):
    if (
        row["permission_status"] != "approved"
        or not row["permission_evidence"].strip()
        or row["reuse_status"] != "approved"
    ):
        raise ValueError("Missing source or reuse approval")


def approved_pages(manifest, register):
    with register.open(encoding="utf-8-sig", newline="") as f:
        sources = list(csv.DictReader(f))
    for entry in json.loads(manifest.read_bytes()):
        (row,) = [r for r in sources if r["source_id"] == entry["source_id"]]
        check_approval(row)
        if entry.get("privacy_reviewed") is not True:
            raise ValueError("Missing privacy review")
        path = (manifest.parent / entry["file"]).resolve()
        if not path.is_relative_to(manifest.parent.resolve()):
            raise ValueError("File outside reviewed folder")
        data = path.read_bytes()
        if digest(data) != entry["reviewed_sha256"]:
            raise ValueError("Reviewed file changed")
        kind = {".pdf": "pdf", ".md": "markdown", ".txt": "text"}[path.suffix.lower()]
        fields = {
            "source_id": row["source_id"],
            "source_uri": row["source_url"],
            "publisher": row["publisher_or_owner"],
            "permission_status": "approved",
            "language": entry["language"],
            "document_hash": digest(data),
            "source_type": kind,
            "document_id": entry["document_id"],
            "source_title": entry["title"],
            "retrieved_at": entry["retrieved_at"],
            "published_at": entry.get("published_at"),
        }
        if "notice" in entry:
            # The input is a reviewed, redacted transcription, never the raw OCR.
            folder = Path(entry["document_id"])
            if kind != "text" or not re.fullmatch("[a-f0-9]{16}", entry["document_id"]):
                raise ValueError("Expected a notice ID and reviewed text")
            directory = ROOT / "src/data/estjt_notices" / folder
            (record,) = [
                r
                for r in json.loads((directory / "metadata.json").read_bytes())
                if r["local_path"] == entry["notice"]
                and r["source_url"] == row["source_url"]
                and r["document_id"] == entry["document_id"]
            ]
            (image,) = [r for r in sources if r["source_url"] == record["image_url"]]
            check_approval(image)
            ocr = json.loads(
                (
                    directory / Path(record["local_path"]).with_suffix(".json").name
                ).read_bytes()
            )
            if Path(ocr["folder"]) / ocr["source_file"] != Path(record["local_path"]):
                raise ValueError("OCR source mismatch")
            fields.update(
                source_type="estjt",
                page=record["page_index"],
                source_title=record["title"],
                retrieved_at=record["downloaded_at"],
                published_at=record["published_at"],
                ocr_method=ocr["model"],
                ocr_quality=entry["ocr_quality"],
                document_hash=entry["document_hash"],
            )
        yield from blocks(data, Page(**fields))


def export(chunks, destination):
    validator = Draft202012Validator(json.loads(SCHEMA.read_bytes()))
    seen = set()
    lines = []
    for c in chunks:
        validator.validate(c.model_dump(mode="json"))
        if c.chunk_id in seen:
            raise ValueError("Duplicate chunk")
        seen.add(c.chunk_id)
        lines.append(c.model_dump_json())
    if not lines:
        raise ValueError("No chunks to export")
    destination.parent.mkdir(exist_ok=True, parents=True)
    tmp = destination.with_suffix(".jsonl.tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf8")
    tmp.replace(destination)


if __name__ == "__main__":
    pages = approved_pages(
        ROOT / "src/data/reviewed/manifest.json", ROOT / "docs/SOURCE_REGISTER.csv"
    )
    corpus = (
        c for page, text in pages for c in split_page(text, page, "structure", 1000)
    )
    export(corpus, ROOT / "data/processed/chunks.jsonl")
