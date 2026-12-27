# Phase 0 rate-extraction evidence

## Reproduction

Run from the repository root:

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.rate_evidence
.venv/Scripts/python.exe -m pytest src/project_4/tests/test_rate_extractor.py src/project_4/tests/test_parser_regressions.py src/project_4/tests/test_quote_result.py src/project_4/tests/test_rate_request.py -q --junitxml=reports/phase-0-rate-tests.xml
```

Outputs: reports/phase-0-rate-extraction.csv and
reports/phase-0-rate-extraction-traces.jsonl; regression evidence in
reports/phase-0-rate-tests.xml. CSV/JSONL use UTF-8. Reproduction overwrites these
reports with the new evaluation timestamp, not the original fixtures.

## Method

The existing parsers run through fixture-only subclasses. Page retrieval invokes
read_fixture directly; instrument enrichment uses cached JSON only. HTTP sessions
are patched to reject network requests. No fixture or cache is updated. This tests
historical extraction, not live connectivity, market accuracy, or instructor approval
of the fixtures. Successful rows pass the existing QuoteResult model validations.

The report preserves the original retrieval timestamp and records evaluation time,
fixture bytes SHA-256, source URL, mode, amount, unit/currency and parser diagnostics.
Original checksum verification is distinguished from calculating a hash now.
TGJU fixtures lack historical hashes; the Estjt fixture has a verified hash.
Instrument metadata caches do not provide independent timestamped profile provenance.
Estjt instrument unit/purity assumptions are inherited from the parser and are not
independently verified by this run.

## Results

| Fixture | Validated quotes | Diagnostics |
|---|---:|---:|
| gold-chart.html | 2 | 10 |
| currency.html | 35 | 1 |
| coin.html | 10 | 0 |
| estjt.html | 9 | 0 |
| Total | 56 | 11 |

All diagnostics are missing instrument currency/unit cache files. Gold gaps:
geram18, gold_740k, geram24, gold_mini_size, mesghal, gold_17, gold_17_transfer,
gold_17_coin, gold_melted_wholesale, gold_world_futures. Currency gap: price_sar.
These are enrichment failures, not evidence that the underlying price rows are
absent or malformed. No units/currencies were fabricated to fill them.

167 existing parser/request/result regression tests pass. Synthetic missing,
invalid and ambiguous cases in those tests are separate from the real fixture
extraction results; the report does not relabel them as observed source failures.

## Freshness

All report rows are fixture-mode and current_price_claim=false. The one-hour age
threshold is an explicit evidence-run policy for flagging old captures, not a
production trading freshness guarantee. All supplied fixtures exceed it. Age is
measured from capture time; the actual source update timestamps are unresolved,
so source_time_raw is retained and source_update_timestamp remains null.
Staleness is independent of parsing success. A stale historical fixture may parse
correctly and must still never be described as a current quote.

## Remaining limitations

Obtain timestamped profile evidence for the 11 missing cache entries before
claiming complete coverage of the gold and currency fixtures. Then rerun the
same command. Existing source scope/reuse uncertainties remain as documented in
docs/ACCESS_AND_PERMISSIONS.md. This report does not close those gates.


## Partial metadata resolution

Captured and hash-verified profile evidence for geram18, gold_740k, geram24,
gold_mini_size, mesghal, gold_17 and gold_17_transfer. Historical fixture extraction
now yields 63 validated quotes and four metadata diagnostics. Remaining:
gold_17_coin, gold_melted_wholesale, gold_world_futures, price_sar. New profile
capture timestamps are separate from historical rate capture timestamps; this is
not proof that metadata was identical at the old price timestamp. The report now
includes profile URLs, timestamps, hashes and legacy-cache provenance flags.

Automatic review rejected an unexpected request to dc.services.visualstudio.com
during capture, unrelated to the requested TGJU retrieval. Its telemetry payload
was not established as safe or authorized. No retry or bypass was attempted;
remaining external capture is blocked pending investigation/approval.
