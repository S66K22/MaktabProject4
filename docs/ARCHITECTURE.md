# Project 4 architecture

The conceptual target diagram is in images/Project-Definition4-conceptual-architecture.svg
with editable topology in the matching .mmd file. It is not a claim that every
service or route is implemented.

## Responsibilities and current status

| Component | Responsibility | Current status |
|---|---|---|
| Ingestion | Approved bounded crawl, OCR, immutable source provenance | Crawler and OCR loader prototype; two-notice replay verified |
| Qdrant | Dense evidence retrieval with metadata filters | Prototype and controlled embedding comparison working |
| Router | Six intent paths: RAG, quote, calculate, Divar, clarify, out-of-scope | Phase 1 comparison pending |
| Knowledge answer | Grounded Persian response with valid source/chunk citations | Phase 3 implementation pending |
| Quote | Parse source rates with units, timestamps, mode and diagnostics | Parsers and historical fixture evidence working; four enrichment gaps |
| Calculation | Decimal computation with validated inputs and explicit rate units | Target Phase 5 tool; benchmark examples prepared |
| Divar | Read-only category resolution and bounded user-requested searches | Live adapter smoke verified; full Host integration pending |
| Gmail | Review exact draft then confirm through trusted Host | Local stdio MCP and confirmed real draft test verified |
| FastAPI | Schema validation, routing, status, observability and cache | Phase 6 pending |
| Background ingestion | Trackable job status and reproducible batch ingestion | Selected readiness option; Phase 6 implementation pending |

## Request and evidence contracts

The Host owns authorization, validation, confirmation and allowed operations.
An LLM may propose tool arguments but cannot grant permission. Draft confirmation
must never be model-controlled; the privileged MCP creation tool is hidden from
its tool loop. MCP exposes no send/read operation; Gmail OAuth compose scope is
broader than the server interface, so token access remains sensitive.

Knowledge passages retain stable chunk/document IDs, source URL and location.
Rates stay in the quote tool; changing live rates and marketplace advertisements
are not embedded as durable knowledge. Divar prices are seller asking prices in
Toman, never official quotes or appraisals. Keep clarification distinct from
upstream failure, no results and unsupported scope.

## Persistence and reproducibility

Current knowledge snapshot uses 64 chunks and cached 1024-dimensional vectors.
Development comparisons rebuild isolated collections; persistent service Qdrant
storage is future deployment work. Source metadata distinguishes publication,
capture and evaluation timestamps. Original hashes and newly calculated baselines
are not interchangeable. Cache dependencies must include corpus/model/prompt
versions; financial/marketplace results need documented short TTLs.

No secrets enter reports, prompts, fixtures or diagrams. .secrets/ and .env are
ignored. Preserve redacted trace IDs and outcomes, not credentials or mail content.
External services can fail: return a source-labeled approved fixture only when
available, otherwise an explicit unavailable state. Never invent live results.
