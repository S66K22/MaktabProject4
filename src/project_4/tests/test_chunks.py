import json

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from project_4.ingestion.chunk_demo import ROOT, TEXT, example
from project_4.ingestion.chunks import Chunk, Page, split_page


def test_sample():
    schema = json.loads((ROOT / "docs/CHUNK_METADATA_SCHEMA.json").read_bytes())
    assert schema == Chunk.model_json_schema()
    validator = Draft202012Validator(schema)
    records = example()
    assert records == example()
    assert len({c.chunk_id for c in records}) == len(records)
    lines = (ROOT / "data/processed/chunks.sample.jsonl").read_bytes().splitlines()
    assert [json.loads(line) for line in lines] == [
        c.model_dump(mode="json") for c in records
    ]
    for c in records:
        validator.validate(c.model_dump(mode="json"))
        assert TEXT[c.start_char : c.end_char] == c.text
        assert len(c.text) == c.chunk_size_chars <= 80
    for method in ("fixed", "structure"):
        chunks = [c for c in records if c.chunker == method]
        assert "".join(c.text[c.overlap_chars :] for c in chunks) == TEXT
    assert records[1].overlap_chars == 12
    assert records[-1].section_path == ["راهنمای فروشگاه", "فاکتور"]


def test_limits_and_permissions():
    fields = example()[0].model_dump(include=set(Page.model_fields))
    with pytest.raises(ValidationError):
        Page(**(fields | {"permission_status": "scope_unspecified"}))
    page = Page(**fields)
    with pytest.raises(ValueError):
        split_page("abc", page, "fixed", 3, 3)
    assert split_page("", page, "fixed") == []
    chunks = split_page("abcdefgh", page, "structure", 3)
    assert [c.text for c in chunks] == ["abc", "def", "gh"]
    assert (
        split_page("abcdefgh", page, "structure", 4)[0].chunk_id != chunks[0].chunk_id
    )
