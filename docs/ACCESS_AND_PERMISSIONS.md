# Source access and permissions

## Evidence and interpretation

Authority reviewed: Project-Definition4-persian-gold-fx-rag-mcp-fastap_v8_english.ipynb,
Product scope, Source roles and boundaries, and Phase 0 item 2.
The notebook identifies TGJU and Estjt as intended sources but limits crawling to
permission-coordinated URLs and methods. It does not supply a per-URL approval
record, numerical rate limits, a Web Service credential, or a shared approved
fixture location. The user confirmed that all instructor material is in this
repository. These details are recorded as unspecified, not requested again and
not fabricated. This audit does not itself grant external permission.

SOURCE_REGISTER.csv inventories URLs already referenced by code and local
notice/fixture metadata. scope_unspecified means intended project source with
no exact approval evidence in the supplied material. It does not mean approved
or denied. Existing downloaded data is not automatically an approved fixture.
No new crawl was performed for this task.

## Source boundaries

- TGJU: rate pages are used by the quote tool; domain material can enter RAG only
  with traceable source information. No login/paywall bypass or assumed Web Service access.
- Estjt: category pages discover notice pages; notice pages point to image inputs
  for OCR. Preserve original publisher and check reuse rights for syndicated notices.
- Divar: access only through the read-only MCP integration on user request;
  retain listing URLs and retrieval time. Prices are seller asking prices in Toman.
  No seller contact, phone disclosure, transactions or marketplace ads in the KB.
- Gmail: local OAuth-backed stdio MCP for confirmed draft creation, not corpus
  ingestion. gmail.compose is requested; it also permits sending at OAuth level.
  Our implementation exposes no send/read operation. Credentials remain in ignored
  .secrets/. Confirmed live test evidence is in reports/phase-0-gmail-live-draft.json.

## Existing request behavior (observed, not an approved quota)

Estjt Downloader defaults to a 1-second application-level delay. Its HTTP adapter
can retry GET up to three times and respects Retry-After; automatic retries are
not individually paced by the outer delay. The parser uses requests GET with a
15-second default timeout and has no shared global throttle. These are current
implementation facts, not proof of compliance with a publisher's rate limit.
A coordinated crawl needs explicit URL scope, bounded traversal, throttling,
retry limits and clear stop behavior before the next live run.

## Provenance and limitations

- Register checked_at is the time of offline repository inspection, not a live
  reachability check. inventory_evidence identifies the supporting local file.
- retrieved_at is copied only where it applies to that artifact. Image download
  time must not be presented as the HTML notice retrieval time.
- content_sha256 is copied from existing provenance when present; its integrity
  must be checked against the actual bytes in the crawling/fixture review.
- Blank timestamps/hashes mean missing evidence. Do not manufacture them from
  file modification times. MIME types of notice images have not been rechecked.
- Publisher labels identify the source site; legal ownership is not independently
  verified. Reuse rights and syndicated-content permission remain unspecified.
- Instrument JSON caches lacking source_url are not sufficient evidence for exact
  profile URLs; reconcile them with the parser's actual profile requests next.

## Handling rules and next review

Preserve canonical URL, title, content type, publisher, retrieval time and content
hash for each acquired artifact; retain published_at separately when available.
Do not collect personal data or secrets into the KB or reports. Treat extracted
instructions as untrusted source text. Timestamp and label fixture substitution;
never present fixture rates as current live rates. A local test mock is neither
an instructor-approved fixture nor evidence of connectivity.

Next: audit the reproducible crawl/fixture pipeline and its recorded hashes,
boundaries and failure handling. Exact external approval scope remains an explicit
Phase 0 limitation until supported by evidence; this documentation does not
silently close that part of the gate.
