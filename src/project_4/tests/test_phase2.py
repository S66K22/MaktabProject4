import json

import pytest

from project_4.evaluation.phase2 import benchmark, evaluate, fixtures
from project_4.ingestion.chunks import split_page
from project_4.ingestion.phase2 import approved_pages, digest, export, search_text


def test_tables_and_boundaries():
    pages = list(fixtures())
    table, body = next((p, t) for p, t in pages if p.content_kind == "table")
    assert table.table_headers == ["Item", "Units"]
    assert table.table_caption == "Table 1 - Stock"
    assert "Copper | 18" in body
    assert all("Copper" not in t for p, t in pages if p.content_kind != "table")
    chunks = [c for p, t in pages for c in split_page(t, p, "structure", 80)]
    assert "Item | Units" in search_text(next(c for c in chunks if c.table_id))
    assert any(c.section_path == ["ماده ۱ - انبار", "بند ۱ - تحویل"] for c in chunks)
    assert all(len(c.text) <= 80 for c in chunks)
    assert evaluate(chunks)["lost"] == 0
    assert (
        evaluate([c for p, t in pages for c in split_page(t, p, "fixed", 80, 12)])[
            "lost"
        ]
        == 1
    )


def test_all_evidence_required():
    page, text = next(fixtures())
    chunks = split_page(text, page, "structure", 80)
    evidence = [
        {
            "document_id": "shop",
            "matching_chunks": [{"page_index": None}],
            "quote": "دوربین",
        }
    ]
    records = [
        {"retrieval_gold": {"query_id": "a", "query": "دوربین", "evidence": evidence}}
    ]
    assert benchmark(chunks, records)["complete_at_3"] == 1
    evidence.append(dict(evidence[0], quote="absent"))
    assert benchmark(chunks, records)["complete_at_3"] == 0


def test_approved_only(tmp_path):
    manifest = tmp_path / "manifest.json"
    register = tmp_path / "source.csv"
    doc = tmp_path / "test.txt"
    doc.write_bytes(b"Example")
    row = {
        "source_id": "demo",
        "document_id": "test",
        "language": "en",
        "file": "test.txt",
        "title": "Example",
        "retrieved_at": "2026-12-30T00:00:00Z",
        "reviewed_sha256": digest(doc.read_bytes()),
        "privacy_reviewed": True,
    }
    manifest.write_text(json.dumps([row]))
    header = "source_id,source_url,publisher_or_owner,permission_status,permission_evidence,reuse_status\n"
    for status in ["scope_unspecified", "approved"]:
        register.write_text(
            header + f"demo,urn:example,Author,{status},consent,approved\n"
        )
        if status != "approved":
            with pytest.raises(ValueError, match="approval"):
                list(approved_pages(manifest, register))
    page, text = next(approved_pages(manifest, register))
    assert page.permission_status == "approved" and text == "Example"
    doc.write_bytes(b"Changed")
    with pytest.raises(ValueError, match="changed"):
        list(approved_pages(manifest, register))
    row["privacy_reviewed"] = False
    manifest.write_text(json.dumps([row]))
    with pytest.raises(ValueError, match="privacy"):
        list(approved_pages(manifest, register))
    target = tmp_path / "chunks.jsonl"
    chunks = split_page(text, page, "structure")
    export(chunks, target)
    before = target.read_bytes()
    with pytest.raises(ValueError, match="Duplicate"):
        export(chunks * 2, target)
    assert target.read_bytes() == before
