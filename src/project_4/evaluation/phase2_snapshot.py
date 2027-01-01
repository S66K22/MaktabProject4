"""Measure boundaries on the frozen Phase 0 snapshot in memory. Export only scores."""

import json
from statistics import median

from project_4.evaluation.phase2 import cosine, terms
from project_4.ingestion.chunks import boundaries
from project_4.ingestion.phase2 import ROOT, digest

SNAPSHOT = ROOT / "src/project_4/outputs/evaluations/comparison_001/chunks.json"
BENCHMARK = ROOT / "data/benchmark/benchmark_v1.jsonl"


def reconstruct(rows):
    pages = {}
    for row in sorted(rows, key=lambda r: r["metadata"]["start_index"]):
        m = row["metadata"]
        key = m["document_id"], m["page_index"]
        start = m["start_index"]
        text = row["page_content"]
        previous = pages.get(key, "")
        if not 0 <= start <= len(previous):
            raise ValueError("Gap in frozen page offsets")
        shared = min(len(previous) - start, len(text))
        if previous[start : start + shared] != text[:shared]:
            raise ValueError("Inconsistent overlapping text")
        pages[key] = previous + text[shared:]
    return pages


def measure(pages, questions, method, overlap):
    spans = []
    repeated = 0
    heading_count = 0
    for key, text in sorted(pages.items()):
        previous = 0
        for start, end, path in boundaries(text, method, 1000, overlap):
            repeated += max(previous - start, 0)
            previous = end
            heading_count += bool(path)
            body = text[start:end]
            spans.append((key, body, terms("\n".join([*path, body]))))
    sizes = [len(body) for _, body, _ in spans]
    cases = {}
    intact = found = total = 0
    for q in questions:
        if not q["evidence"]:
            continue
        query = terms(q["query"])
        scores = [cosine(query, words) for _, _, words in spans]
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        ranks = []
        for e in q["evidence"]:
            locations = {
                (e["document_id"], m["page_index"]) for m in e["matching_chunks"]
            }
            if not any(e["quote"] in pages.get(k, "") for k in locations):
                raise ValueError(f"Missing original evidence for {q['query_id']}")
            hits = {
                i
                for i, (key, body, _) in enumerate(spans)
                if key in locations and e["quote"] in body
            }
            rank = next(
                (n for n, i in enumerate(order, 1) if i in hits and scores[i] > 0), None
            )
            intact += bool(hits)
            found += rank is not None and rank <= 3
            total += 1
            ranks.append({"intact": bool(hits), "rank": rank})
        cases[q["query_id"]] = ranks
    complete = [
        max(r["rank"] for r in rows) if all(r["rank"] for r in rows) else None
        for rows in cases.values()
    ]
    if not total:
        raise ValueError("No evidence to evaluate")
    first = [
        min((e["rank"] for e in rows if e["rank"]), default=None)
        for rows in cases.values()
    ]
    return {
        "count": len(spans),
        "minimum": min(sizes),
        "median": median(sizes),
        "maximum": max(sizes),
        "mrr": sum(1 / r for r in first if r) / len(first),
        "with_headings": heading_count,
        "chars": sum(sizes),
        "repeated": repeated,
        "passages": total,
        "intact": intact,
        "found_at_3": found,
        "recall_at_3": found / total,
        "complete_at_3": sum(bool(r and r <= 3) for r in complete),
        "cases": cases,
    }


def main():
    data = SNAPSHOT.read_bytes()
    raw = BENCHMARK.read_bytes()
    pages = reconstruct(json.loads(data)["chunks"])
    questions = [
        q for line in raw.splitlines() if (q := json.loads(line).get("retrieval_gold"))
    ]
    result = {
        "snapshot_sha256": digest(data),
        "benchmark_sha256": digest(raw),
        "pages": len(pages),
        "documents": len({k[0] for k in pages}),
        "unanswerable": [q["query_id"] for q in questions if not q["evidence"]],
    }
    for method, overlap in [("fixed", 100), ("structure", 0)]:
        result[method] = measure(pages, questions, method, overlap)
        print(method, {k: v for k, v in result[method].items() if k != "cases"})
    (ROOT / "reports/phase-2-snapshot.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
