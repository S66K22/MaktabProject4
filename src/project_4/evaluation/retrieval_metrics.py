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
    return 1. / rank
    