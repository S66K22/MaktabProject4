from contextlib import closing

import pytest
from qdrant_client import QdrantClient, models

from project_4.evaluation.benchmark import run_benchmark, summarize_benchmark


def test_benchmark_scores_evidence_and_excludes_negatives():
    with closing(QdrantClient(":memory:")) as client:
        client.create_collection(
            "test",
            vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE),
        )
        metadata = {
            "document_id": "gold",
            "local_path": "gold/page.jpg",
            "page_index": 1,
            "start_index": 0,
        }
        client.upsert(
            "test",
            points=[
                models.PointStruct(
                    id=1, vector=[1.0, 0.0], payload={"metadata": metadata}
                )
            ],
        )
        queries = [
            {
                "query_id": "positive",
                "category": "direct",
                "answerable": True,
                "filters": None,
                "evidence": [
                    {
                        "matching_chunks": [
                            {
                                k: metadata[k]
                                for k in ("local_path", "page_index", "start_index")
                            }
                        ]
                    }
                ],
            },
            {
                "query_id": "negative",
                "category": "excluded",
                "answerable": False,
                "filters": {
                    "must": [{"key": "document_id", "match": {"value": "absent"}}]
                },
                "evidence": [],
            },
        ]
        vectors = {q["query_id"]: [1.0, 0.0] for q in queries}
        rows = run_benchmark(client, "test", queries, vectors)
        assert rows[1]["returned_count"] == 0
        summary = summarize_benchmark(rows)
        overall = summary[0]
        assert overall["positive_queries"] == 1
        assert overall["negative_queries"] == 1
        assert overall["mrr_at_k"] == 1.0
        assert overall["complete_evidence_at_k"] == 1.0
        assert overall["filter_violation_count"] == 0
        assert (
            next(r for r in summary if r["category"] == "excluded")["mrr_at_k"] is None
        )
        with pytest.raises(ValueError):
            run_benchmark(client, "test", queries, {})
