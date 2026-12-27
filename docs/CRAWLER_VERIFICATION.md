# Crawler verification

## Reproduce (offline; no network requests)

From the repository root, run:

```powershell
.venv/Scripts/python.exe src/ingestion/crawl_sources.py
.venv/Scripts/python.exe -m pytest src/project_4/tests/test_estjt_download.py src/project_4/tests/test_load_documents.py -q
```

Default output audit: src/data/estjt_notices.
Report: reports/phase-0-crawler-verification.csv.

## Observed evidence

31 notice metadata files reference 33 nonempty image files. All 33 referenced
files were found and current SHA-256 digests were computed into the report.
None has a historical content_sha256 in its metadata. Therefore integrity against
the original download is unverified; this is not a hash-match pass. Metadata and
OCR files were not modified and original timestamps were not rewritten.

No saved notice/category HTML exists in the inspected source data. The existing
HTML fixtures are rate pages, not notice pages. Real-page title/date/image
selector validation is therefore NOT VERIFIED. Unit tests with synthetic HTML
exercise boundary behavior but do not establish compatibility with the site.
Visual adjudication against original notice pages also remains pending.

## Next capture and replay

When exact crawl scope is confirmed, an explicit bounded capture can be run:

```powershell
.venv/Scripts/python.exe src/ingestion/crawl_sources.py --live --max-pages 1 --max-notices 2 --output outputs/estjt-capture
```

This command makes network requests; it was NOT executed for this review.
It writes raw HTML/provenance under _pages, image hashes and timestamps in metadata,
and then audits saved files. Replay offline with --output outputs/estjt-capture.
If article selectors fail, retain the saved HTML and fix/test against those bytes;
do not broaden extraction to arbitrary page descendants. A successful parse still
needs visual verification of the title, timestamp and exact notice image list.

Existing cached images can be hashed as a baseline at inspection time, but doing
so must not be represented as proof of the original content or retrieval time.
The verifier records current digests only in the report.

## Regression coverage

Offline tests cover article/sidebar boundaries, external URL rejection,
complete metadata preservation after a failed rerun, and corrupt-metadata cleanup.
Further real-snapshot checks must verify successful rerun timestamp/hash stability
and title/date accuracy. This portion of Phase 0 is not yet closed.


## Captured notice replay update

The user captured one category page and two notice pages. Initial extraction
failed because this Estjt theme uses .content.tbox > .text rather than standard
WordPress article selectors. Added a heading-associated, direct-child fallback
and included the article header in raw publication-date extraction. Offline
replay now passes for both saved notice HTML hashes and extracts notice image
links without sidebar links. See reports/phase-0-crawler-capture-verification.csv.
The initial capture manifest remains empty: image download/hash and successful
rerun timestamp verification still require a bounded rerun with the corrected
parser. No original capture errors were overwritten by the offline replay.


## Successful image capture and offline rerun

The corrected bounded capture contains two notices with one image each and zero
errors. Both image hashes match the metadata. Offline verification reports four
passes (two notice HTML snapshots and two images). An isolated temporary copy
was replayed against saved category/notice HTML with network calls prohibited:
both metadata files remained byte-identical, preserving downloaded_at and hashes.
The original capture was not changed during replay. This verifies cached rerun
stability for these two examples, not site-wide compatibility or OCR accuracy.
