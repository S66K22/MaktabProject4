# Phase 0 vector knowledge-base prototype

## Status and source artifacts

Working prototype with frozen corpus and saved retrieval evidence. This is not
Phase 2 metadata-schema completion or full Phase 4 RAG evaluation.

- Notebook: src/notebooks/02_retrieval_comparison.ipynb.
- Corpus: src/project_4/outputs/evaluations/comparison_001/chunks.json.
- Saved run: benchmark_runs/20261223T094126_783636Z/results.json under that directory.
- Benchmark: src/notebooks/retrieval_questions.json (estjt-retrieval-v1).
- Extraction/evaluation code: src/project_4/ingestion and src/project_4/evaluation.

The frozen snapshot contains 64 chunks from Estjt OCR notices. Source URLs,
document IDs, image paths, page indices, OCR-model labels and start offsets are
preserved. Access/reuse approval details remain unspecified as recorded in
ACCESS_AND_PERMISSIONS.md; technical traceability is not approval evidence.
Live prices and marketplace ads are not part of this knowledge index.

## Configuration

RecursiveCharacterTextSplitter: separators double-newline, newline, period,
space and empty string; chunk_size=1000 characters, chunk_overlap=100,
add_start_index=True. Chunk IDs are SHA-256 identities persisted in the snapshot.
Qdrant point IDs are deterministic UUID5 values derived from those chunk IDs.

Both collections use unnamed dense vectors, 1024 dimensions and cosine distance:
estjt_cohere for cohere/embed-5-fast and estjt_voyage for mongodb/voyage-4.
OpenRouter is the configured embedding endpoint. Document and query input types
are search_document and search_query respectively. The notebook rebuilds isolated
in-memory Qdrant collections from saved document vectors for each comparison.
No reranker, BM25, query rewriting or rejection threshold is applied.

## Exported evidence

- data/processed/phase0-vector-kb.sample.jsonl: one actual gold-evidence chunk
  from Q001, with stable identity, text and source metadata. The machine-specific
  JSONLoader source path is excluded from this export; the frozen snapshot is unchanged.
- reports/phase-0-vector-retrieval.csv: 172 individual retrieved ranks across both
  models, with query, score, chunk/document/source URL, page and character offset.
- reports/phase-0-vector-metrics.csv: overall and category summaries at k=1,3,5.

The exporter verifies corpus/benchmark byte hashes against the run manifest,
checks every exported point's text and metadata against the frozen snapshot, and
preserves the original run ID. This is an export of measured results, not a new
model run. Empty result lists contribute no rank rows; their metric denominators
remain in the saved run and summary CSV.

## Results

20 development questions: 18 answerable and 2 unanswerable.

| Model | Hit@1 | MRR@3 | Evidence coverage@3 | Complete evidence@3 |
|---|---:|---:|---:|---:|
| Cohere | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Voyage | 0.9444 | 0.9722 | 1.0000 | 1.0000 |

Both have zero filter violations. Cohere is the provisional dense baseline;
results do not establish superiority outside this small development set. Evidence
coverage is recall over required gold evidence groups, not conventional chunk
Recall@k. Unanswerable queries are excluded from positive quality averages;
filter compliance alone does not demonstrate abstention. Search timings exclude
embedding API latency. Cost measurements and public model evidence remain pending.

## Reproduction

With the existing project environment and saved artifacts, run offline:

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.export_phase0_kb
```

The exporter makes no API calls and overwrites only the listed exports. Running
the full notebook may call embedding APIs if caches are missing. Keep corpus,
benchmark and model configuration fixed when comparing results.

## Limitations and next gates

Gold evidence is text-verified with image review pending, per benchmark metadata.
A traced sample is not an assertion that all OCR is correct. This prototype does
not implement final chunk metadata contracts, held-out evaluation, answer generation,
citation checking, abstention or source authorization enforcement. Complete the
broader route/tool/answerability benchmark and model research separately.
