"""Export Phase 0 KB evidence from a saved run without network or re-embedding."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
COMPARISON = ROOT / "src/project_4/outputs/evaluations/comparison_001"
RUN = COMPARISON / "benchmark_runs/20261223T094126_783636Z/results.json"


def main():
    report = json.loads(RUN.read_text(encoding="utf-8"))
    snapshot_path = COMPARISON / "chunks.json"
    benchmark_path = ROOT / "src/notebooks/retrieval_questions.json"
    for path, expected in [
        (snapshot_path, report["corpus_sha256"]),
        (benchmark_path, report["benchmark_sha256"]),
    ]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Saved run dependency hash mismatch: {path}")
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    chunks = {r["chunk_id"]: r for r in snapshot["chunks"]}
    assert len(chunks) == snapshot["chunk_count"] == report["chunk_count"]
    queries = {q["query_id"]: q for q in report["queries"]}
    rows = []
    for model, results in report["results"].items():
        for result in results:
            for rank, point in enumerate(result["retrieved"], 1):
                chunk_id = point["payload"]["chunk_id"]
                chunk = chunks[chunk_id]
                if (
                    chunk["page_content"] != point["payload"]["page_content"]
                    or chunk["metadata"] != point["payload"]["metadata"]
                ):
                    raise ValueError("Retrieved payload differs from frozen corpus")
                md = chunk["metadata"]
                rows.append(
                    {
                        "run_id": report["run_id"],
                        "model": report["models"][model],
                        "query_id": result["query_id"],
                        "query": queries[result["query_id"]]["query"],
                        "category": result["category"],
                        "answerable": result["answerable"],
                        "rank": rank,
                        "score": point["score"],
                        "chunk_id": chunk_id,
                        "document_id": md["document_id"],
                        "source_url": md["source_url"],
                        "page_index": md["page_index"],
                        "start_index": md["start_index"],
                        "filter_violation_count": result["filter_violation_count"],
                    }
                )
    destination = ROOT / "reports/phase-0-vector-retrieval.csv"
    with destination.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (ROOT / "reports/phase-0-vector-metrics.csv").open(
        "w", encoding="utf-8", newline=""
    ) as fp:
        writer = csv.DictWriter(fp, fieldnames=list(report["summary"][0]))
        writer.writeheader()
        writer.writerows(report["summary"])
    # A small traceable sample of the benchmark's first evidence group.
    result = report["results"]["cohere"][0]
    gold = queries[result["query_id"]]["evidence"][0]["matching_chunks"]
    selected = [
        c
        for c in chunks.values()
        if any(
            all(
                c["metadata"][k] == m[k]
                for k in ("local_path", "page_index", "start_index")
            )
            for m in gold
        )
    ]
    sample = ROOT / "data/processed/phase0-vector-kb.sample.jsonl"
    sample.parent.mkdir(parents=True, exist_ok=True)
    with sample.open("w", encoding="utf-8") as fp:
        for chunk in selected:
            md = {k: v for k, v in chunk["metadata"].items() if k != "source"}
            fp.write(
                json.dumps(
                    {
                        "chunk_id": chunk["chunk_id"],
                        "page_content": chunk["page_content"],
                        "metadata": md,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    print(
        f"Exported {len(rows)} retrieved ranks; {len(selected)} sample chunks; saved run hashes and payloads verified."
    )


if __name__ == "__main__":
    main()
