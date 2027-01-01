# Phase 2 | Ingestion and retrieval pilot

Structure v2 kept the full answer together for all nine sample questions. Use it as the next candidate. Its performance on the shared Persian benchmark remains unknown.

## Measured results on original examples

Seven Persian questions cover a shop guide and numbered rules. Two English questions cover a generated PDF stock table. Each question has one expected passage. The same word-count search ranked both sets. A hit requires the complete passage in one chunk from the correct document. Recall measures how often a hit appears in the first k results. MRR averages the reciprocal of the first correct rank, with zero for a miss.

| Method | Chunks | Shortest / median / longest | Repeated chars / stored | Recall@1 | Recall@3 | MRR |
|---|---:|---|---|---:|---:|---:|
| Fixed v1, 80 chars, overlap 12 | 8 | 15 / 66.5 / 80 | 48 / 480 | 8/9 | 8/9 | 0.889 |
| Structure v2, 80 chars, overlap 0 | 8 | 15 / 59.5 / 74 | 0 / 432 | 9/9 | 9/9 | 1.000 |

The fixed boundary at character 80 split the spare-key instruction. The next window began at 68, after the sentence began at 66. More search results could not restore the full sentence inside one chunk. Structure kept characters 66 through 100 together. For the PDF, both methods found the row Copper | 18 with the context Item | Units and Table 1 - Stock. These examples are small and designed to test boundaries. They cannot establish which method is best on unseen notices.

## Visual OCR review

I compared the original page 1 image of Estjt notice b9b67283da89c441 (notice 51, file 001_1806f4f8f15e.jpg) with the stored gemini-helium OCR for RET-Q006. The key requirement about suppliers with police approval agrees with the scan. The OCR flattens layout. This check covers the relevant passage only. The scan contains personal and contact details and remains outside the export.

## Remaining work

All 76 source-register entries still have unspecified permission. No approved manifest was available. The real chunks.jsonl and approved comparison were not generated. Review permitted files and redactions, then run the [approved workflow](../docs/INGESTION_PIPELINE.md). Confirm table layout and assess missing context on those results before final selection.

[Experiment settings](../docs/CHUNKING_EXPERIMENTS.md) · [Question-level results](phase-2-demo.json)
