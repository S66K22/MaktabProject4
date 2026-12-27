import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from project_4.evaluation.benchmark_contract import BenchmarkCase, load_benchmark

ROOT = Path(__file__).resolve().parents[3]


def test_shared_benchmark_preserves_existing_gold():
    cases = load_benchmark(ROOT / "data/benchmark/benchmark_v1.jsonl")
    source = json.loads(
        (ROOT / "src/notebooks/retrieval_questions.json").read_text(encoding="utf-8")
    )
    imported = {
        c.retrieval_query_id: c for c in cases if c.origin == "existing_retrieval"
    }
    assert len(imported) == len(source["queries"])
    for query in source["queries"]:
        assert imported[query["query_id"]].retrieval_gold == query
    assert {c.route for c in cases} == {
        "rag",
        "quote",
        "calculate",
        "divar",
        "clarify",
        "out_of_scope",
        "email_draft",
    }
    assert all(
        c.expected.get("execute_tools") is False
        for c in cases
        if c.route in {"clarify", "out_of_scope", "email_draft"}
    )


def test_duplicate_ids_rejected(tmp_path):
    line = (
        (ROOT / "data/benchmark/benchmark_v1.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[0]
    )
    path = tmp_path / "duplicate.jsonl"
    path.write_text(line + "\n" + line, encoding="utf-8")
    with pytest.raises(ValueError):
        load_benchmark(path)


def test_invalid_route_and_confirmation_labels():
    case = load_benchmark(ROOT / "data/benchmark/benchmark_v1.jsonl")[0].model_dump()
    for update in [
        {"route": "send_mail"},
        {"route": "email_draft", "answerability": "supported"},
        {"route": "clarify", "answerability": "supported"},
    ]:
        with pytest.raises(ValidationError):
            BenchmarkCase.model_validate({**case, **update})
