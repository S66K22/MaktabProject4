"""Offline retrieval evaluation using precomputed query vectors."""

from time import perf_counter

from qdrant_client import QdrantClient, models

from project_4.evaluation.retrieval_metrics import evaluate_query
from project_4.retrieval.filters import build_qdrant_filter


def run_benchmark(client, collection_name, queries, query_vectors, ks=(1, 3, 5)):
    """Apply benchmark filters before ranking; score positives and audit all results.

    Filter violations are counted using Qdrant's own filter evaluation on the
    returned IDs. No similarity threshold or abstention policy is assumed.
    """
    if not isinstance(client, QdrantClient):
        raise TypeError("client must be QdrantClient")
    if not ks or any(type(k) is not int or k < 1 for k in ks):
        raise ValueError("ks must contain positive integer cutoffs")
    query_ids = [q["query_id"] for q in queries]
    if not queries or len(set(query_ids)) != len(query_ids):
        raise ValueError("Queries must be nonempty with unique query_id values")
    if set(query_ids) != set(query_vectors):
        raise ValueError("Query vectors must match benchmark query IDs exactly")

    rows = []
    for query in queries:
        query_filter = build_qdrant_filter(query.get("filters"))
        started = perf_counter()
        points = client.query_points(
            collection_name=collection_name,
            query=query_vectors[query["query_id"]],
            query_filter=query_filter,
            limit=max(ks),
            with_payload=True,
        ).points
        search_ms = (perf_counter() - started) * 1000
        violations = 0
        if query_filter is not None and points:
            valid_count = client.count(
                collection_name=collection_name,
                count_filter=models.Filter(
                    must=[
                        query_filter,
                        models.HasIdCondition(has_id=[p.id for p in points]),
                    ]
                ),
                exact=True,
            ).count
            violations = len(points) - valid_count
        row = {
            "query_id": query["query_id"],
            "category": query["category"],
            "answerable": query["answerable"],
            "search_ms": search_ms,
            "returned_count": len(points),
            "filter_violation_count": violations,
            "retrieved": [
                {"id": str(p.id), "score": p.score, "payload": p.payload}
                for p in points
            ],
            "metrics": {},
        }
        if query["answerable"]:
            evaluation = evaluate_query(points, query, ks=ks)
            row["ranks"] = evaluation["ranks"]
            row["metrics"] = evaluation["metrics"]
            for metrics in row["metrics"].values():
                metrics["hit"] = metrics["reciprocal_rank"] > 0
        rows.append(row)
    return rows


def summarize_benchmark(rows, ks=(1, 3, 5)):
    """Macro-average by query, keeping negatives out of positive denominators."""
    summary = []
    for category in ["overall"] + sorted({row["category"] for row in rows}):
        selected = (
            rows
            if category == "overall"
            else [row for row in rows if row["category"] == category]
        )
        positives = [row for row in selected if row["answerable"]]
        for k in ks:

            def average(metric, positives=positives, k=k):
                return (
                    (
                        sum(row["metrics"][str(k)][metric] for row in positives)
                        / len(positives)
                    )
                    if positives
                    else None
                )

            summary.append(
                {
                    "category": category,
                    "k": k,
                    "positive_queries": len(positives),
                    "negative_queries": len(selected) - len(positives),
                    "hit_at_k": average("hit"),
                    "mrr_at_k": average("reciprocal_rank"),
                    "evidence_coverage_at_k": average("coverage"),
                    "complete_evidence_at_k": average("complete"),
                    "filter_violation_count": sum(
                        r["filter_violation_count"] for r in selected
                    ),
                    "mean_search_ms": sum(r["search_ms"] for r in selected)
                    / len(selected),
                }
            )
    return summary
