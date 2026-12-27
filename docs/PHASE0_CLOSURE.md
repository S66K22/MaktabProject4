# Phase 0 final audit

## Verdict

All 18 required artifact paths are present and nonempty. Local technical artifacts
and reproducibility work are complete for the demonstrated prototype scope.
Formal Phase 0 closure is CONDITIONAL, not a full pass: exact external source
approval is unspecified in the supplied instructor material. No permission or
instructor sign-off has been fabricated. A file's existence is not proof of a gate.

## Verified results

| Area | Evidence and outcome |
|---|---|
| Divar MCP | Live discovery, suggestions and one bounded listing search; asking prices labeled |
| Gmail MCP | Local stdio/OAuth, exact preview and explicit confirmation; real draft ID returned, not sent |
| Source inventory | SOURCE_REGISTER.csv and ACCESS_AND_PERMISSIONS.md; existing source URLs and captured profile evidence |
| Crawler | Required entry point, saved two-notice capture, matching HTML/image hashes; cached replay preserves metadata |
| Rates | 63 validated historical quotes, four missing-metadata diagnostics; no current-price claim |
| Vector KB | 64 chunks / 31 notices / 33 pages; 172 saved retrieved ranks and source-linked sample |
| Benchmark | 44 schema-valid development cases; 20 original gold records preserved; authored labels agent-reviewed |
| Model research | Seven role entries with primary links, versions/caveats, measured vs planned results |
| Architecture | Target SVG and editable Mermaid, current-status matrix and boundaries |
| Service plan | Background ingestion with trackable status selected for Phase 6 |
| Validation | Full suite: 231 tests and 119 subtests passed; one existing loader deprecation warning |

Artifact checklist: reports/phase-0-artifact-audit.csv.
Test results: reports/phase-0-final-tests.xml.
Benchmark review: reports/phase-0-benchmark-review.csv.

## Open limitations (not silently resolved)

1. Source approvals: notebook identifies intended sources but supplies no exact
   URL/method approval evidence, publisher reuse permissions or numerical quota.
   Recorded as unspecified, not approved or denied. This remains a formal gate issue.
2. Four profile enrichments: gold_17_coin, gold_melted_wholesale,
   gold_world_futures, price_sar. Automatic review rejected unrelated external
   telemetry during capture; investigation could not establish its origin/payload.
   Do not retry or bypass the rejection. Supported extraction scope is the 63
   validated rows, not all possible instruments. Resolution history is preserved.
3. Gold-image review: 15 pages support the retrieval gold; full visual quote
   equivalence is pending. Current evaluation is text-verified development evidence,
   not image-certified or held-out performance. Carry into OCR/chunk review and
   final retrieval adjudication before stronger model claims.
4. Legacy provenance: some old fixture/profile caches lack original hashes or
   capture timestamps; new hashes cannot establish historic integrity. Newly
   captured metadata is not claimed contemporaneous with historical price captures.
5. Models other than embeddings are Phase 0 shortlists. Controlled Jev/router,
   reranker/generator/judge results belong to subsequent phases; none are fabricated.

## Phase transition

Phase 1 work is planned as Jev vs LLM vs rule classification on the same six-route
benchmark subset. Do not treat this report as instructor approval to waive the
source gate. Existing ingestion/retrieval prototype work preceded that comparison;
retain this chronology rather than claiming the required ordering was followed.
No later-phase paid model runs or live tool actions were performed in this audit.

## Reproduce

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.benchmark_contract
.venv/Scripts/python.exe -m project_4.evaluation.export_phase0_kb
.venv/Scripts/python.exe -m project_4.evaluation.rate_evidence
.venv/Scripts/python.exe src/ingestion/crawl_sources.py --output outputs/estjt-capture --report reports/phase-0-crawler-capture-verification.csv
.venv/Scripts/python.exe -m pytest src/project_4/tests -q --junitxml=reports/phase-0-final-tests.xml
```

These commands use local evidence and perform no external tool actions. Preserve
original fixtures and caches; reports may be regenerated. Secret files stay local
and ignored. Source JSONL/CSV and SVG were parsed during the final audit.
