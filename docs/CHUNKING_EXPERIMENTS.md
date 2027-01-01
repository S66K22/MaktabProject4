# Phase 2 chunking experiments

Run `python -m project_4.ingestion.chunk_demo` to regenerate [six records](../data/processed/chunks.sample.jsonl) for one 175-character Persian shop guide.
Run `python -m project_4.evaluation.phase2` for the [three-file experiment](../reports/phase-2.md).

| Method | Limit | Lengths for the shop guide | Repeated characters |
|---|---:|---|---:|
| Fixed v1 | 80 | 80, 80, 39 | 24 |
| Structure v2 | 80 | 66, 35, 74 | 0 |

Fixed windows advance by 68 characters. Structure v2 keeps the title with the next heading, removing the isolated 18-character title produced by v1. It preserves Markdown parents and recognizes numbered ماده and بند lines. Oversized prose prefers a newline after about 40% of the window, then a space, then the hard limit. Table blocks prefer whole lines. No overlap is added in structure mode.

For approved inputs the comparison uses 1,000 characters per chunk, with 100 shared characters for fixed and zero for structure. Search uses cosine similarity over word counts, with the same scoring function for both methods. It excludes zero scores and breaks ties in input order. The comparison includes each of the 18 answerable shared retrieval cases. Complete evidence at 3 requires every expected quote on the right document and page within the first three results. Missing documents and OCR spelling changes can lower this score. Two questions with no evidence need a separate abstention test.

## Reproduce the frozen snapshot audit

Run `python -m project_4.evaluation.phase2_snapshot` with the existing local Phase 0 file `src/project_4/outputs/evaluations/comparison_001/chunks.json` and the shared benchmark in `data/benchmark/benchmark_v1.jsonl`. The local file is outside Git. The [rank report](../reports/phase-2-snapshot.json) records both input hashes. Reconstruction refuses offsets with gaps, overlapping text that disagrees, and missing original evidence.

Both methods use the production boundary function. Rank ties follow document ID, page and offset. Each expected passage counts once even if overlap produces duplicate matches. Recall@3 divides the number of passages found by all 22 passages. Complete coverage counts a question only when its last required passage ranks at most third. MRR averages the reciprocal of the first relevant rank over 18 questions, with zero for an absent hit.

See [input requirements](INGESTION_PIPELINE.md). The approved comparison has not yet run.
