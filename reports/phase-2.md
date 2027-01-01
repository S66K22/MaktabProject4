# Phase 2 | Document splitting and retrieval

Select **structure v2** for the next retrieval experiment. It kept every expected passage intact and used 3,200 fewer repeated characters. The advantage was small and specific to this local snapshot.

## Persian benchmark on the frozen Phase 0 snapshot

The offline audit reconstructed 33 pages from 64 existing chunks across 31 Estjt notices. It checked overlapping text for agreement, then used the same page boundaries and questions for both methods. Each method had a 1,000-character limit. Both used cosine similarity over word counts. Scores of zero were excluded. Q019 and Q020 have no reference evidence and belong in an abstention test.

| Measurement | Fixed v1, overlap 100 | Structure v2, overlap 0 |
|---|---:|---:|
| Chunks | 65 | 62 |
| Minimum / median / maximum characters | 106 / 958 / 1,000 | 38 / 922.5 / 1,000 |
| Repeated / total characters | 3,200 / 47,731 (6.70%) | 0 / 44,531 |
| Complete passages preserved | 22/22 | 22/22 |
| Passage Recall@3 | 13/22 (59.09%) | 14/22 (63.64%) |
| Questions with all evidence in top three | 10/18 (55.56%) | 11/18 (61.11%) |
| Mean reciprocal rank of first matching passage | 0.6443 | 0.6589 |

For Q014 the two ranks changed from 4 and 1 to 3 and 1. Q012 still missed one passage, even though one rank improved. For Q006, the glass supplier requirement moved from rank 17 to 14. Its text survived both splits. The search failed to rank it high enough. Test semantic retrieval on these misses.

No heading pattern matched the frozen OCR. Structure v2 used line and word boundaries. The two methods also differed in overlap, so the result cannot isolate the effect of headings. This is an offline audit of existing data. Only hashes, counts, question IDs and ranks are saved in the [snapshot report](phase-2-snapshot.json). Original data stays local.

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

All 76 source-register entries still have unspecified permission. No approved manifest was available. The final chunks.jsonl and a comparison on the reviewed export remain pending. Review permitted files and redactions, then run the [approved workflow](../docs/INGESTION_PIPELINE.md). Confirm table layout and recheck the chosen splitter on those results.

[Experiment settings](../docs/CHUNKING_EXPERIMENTS.md) · [Question-level results](phase-2-demo.json)
