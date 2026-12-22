from qdrant_client.http.models.models import ScoredPoint


def first_evidence_rank(points, evidence_group) -> int | None:
    matching_chunks = evidence_group["matching_chunks"]

    for i, point in enumerate(points, start=1):
        chunk = {
            "local_path": point.payload["metadata"]["local_path"],
            "page_index": point.payload["metadata"]["page_index"],
            "start_index": point.payload["metadata"]["start_index"],
        }

        if chunk in matching_chunks:
            return i

    return None


def evidence_coverage_at_k(ranks: list[int | None], k: int) -> float:
    if not isinstance(k, int) or isinstance(k, bool):
        raise TypeError("k must be int")
    if k < 1:
        raise ValueError("k must be 1 and bigger")

    if not isinstance(ranks, list):
        raise TypeError("ranks must be list")

    if len(ranks) == 0:
        raise ValueError("ranks len must be greater than 0")

    for rank in ranks:
        if rank is None:
            continue
        if not isinstance(rank, int) or isinstance(rank, bool):
            raise TypeError("rank must be integer or None")
        if rank < 1:
            raise ValueError("rank must be >= 1")

    accepted_ranks = [rank for rank in ranks if rank is not None and rank <= k]
    return len(accepted_ranks) / len(ranks)


def complete_evidence_at_k(ranks: list[int | None], k: int) -> bool:

    return evidence_coverage_at_k(ranks, k) == 1


def reciprocal_rank_at_k(rank: int | None, k: int) -> float:
    if rank is not None and (not isinstance(rank, int) or isinstance(rank, bool)):
        raise TypeError("rank must be int or None")
    if not isinstance(k, int) or isinstance(k, bool):
        raise TypeError("k must be int")
    if k < 1:
        raise ValueError("k must be positive")
    if isinstance(rank, int) and rank < 1:
        raise ValueError("int rank must be positive")
    if rank is None or rank > k:
        return 0.0
    return 1.0 / rank


def evaluate_query(
    points: list[ScoredPoint], benchmark_query: dict, ks=(1, 3, 5)
) -> dict:
    if not isinstance(points, list):
        raise TypeError("points must be list")
    if any(not isinstance(point, ScoredPoint) for point in points):
        raise TypeError("each point must be ScoredPoint")
    if not isinstance(benchmark_query, dict):
        raise TypeError("benchmark_query must be dict")
    if not isinstance(ks, (list, tuple)):
        raise TypeError("value must be a list or tuple")
    if not ks:
        raise ValueError("ks must not be empty")

    evidence = benchmark_query.get("evidence")
    if evidence is None or len(evidence) == 0:
        raise ValueError("There is no evidence in benchmark")
    if benchmark_query.get("answerable") is not True:
        raise ValueError("This evaluator requires an answerable query")

    ranks = [first_evidence_rank(points, group) for group in evidence]

    all_result = {
        "query_id": benchmark_query.get("query_id"),
        "ranks": ranks,
        "metrics": {},
    }

    found_ranks = [rank for rank in ranks if rank is not None]
    min_rank = min(found_ranks, default=None)

    for k in ks:
        result = {
            "coverage": evidence_coverage_at_k(ranks, k),
            "complete": complete_evidence_at_k(ranks, k),
            "reciprocal_rank": reciprocal_rank_at_k(min_rank, k),
        }

        all_result["metrics"][str(k)] = result

    return all_result
