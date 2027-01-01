import pytest

from project_4.evaluation.phase2_snapshot import measure, reconstruct


def part(offset, text):
    return {
        "metadata": {"document_id": "D", "page_index": 1, "start_index": offset},
        "page_content": text,
    }


def test_restore_overlapping_windows():
    assert reconstruct([part(2, "cde"), part(0, "abc")]) == {("D", 1): "abcde"}
    for invalid in [part(1, "xx"), part(4, "d")]:
        with pytest.raises(ValueError):
            reconstruct([part(0, "abc"), invalid])


def test_complete_vs_partial_retrieval():
    pages = {("D", 1): "gold metal", ("D", 2): "silver coin"}
    evidence = [
        {"document_id": "D", "matching_chunks": [{"page_index": p}], "quote": quote}
        for p, quote in [(1, "metal"), (2, "coin")]
    ]
    questions = [{"query_id": "q", "query": "gold", "evidence": evidence}]
    stats = measure(pages, questions, "fixed", 100)
    assert stats["intact"] == 2
    assert stats["recall_at_3"] == 0.5
    assert stats["complete_at_3"] == 0
    assert stats["mrr"] == 1
    assert "silver" not in str(stats)
    with pytest.raises(ValueError, match="Missing original"):
        measure({("D", 1): "metal"}, questions, "fixed", 100)
