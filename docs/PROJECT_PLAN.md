# Project 4 plan

## Current work · Phase 2

The [snapshot comparison](../reports/phase-2.md) selected structure v2. The reviewed source export is pending permission evidence. The offline evaluation writes no notice text.

## Phase 1 router comparison

The [v4 comparison](../reports/phase-1.md) covers rules, Qwen and Jev on 37
Persian cases. Jev is the selected router. Start with the
[router notebook](../src/notebooks/01_router_basics.ipynb).
Phase 0 source approvals remain open. We started the routing comparison early
using questions already in the project. This change to the original schedule
does not grant source permissions. No new collection or ingestion took place.

## Original Phase 0 plan

1. Record source approvals and the approved Gmail draft-only/test endpoint.
2. Verify Divar initialization, tool discovery and one minimal listing search;
   record real tool schemas, applied filters, URLs and retrieval timestamp.
3. Verify approved Gmail connectivity without reading or sending mail. No draft
   is created without an explicit user request and subsequent confirmation.
4. Audit approved crawl provenance and rate-extraction fixtures and export evidence.
5. Publish the existing vector-KB prototype and versioned benchmark artifacts.
6. Research the required model roles and document provisional selections.
7. Complete architecture and required reports; review the Phase 0 closure checklist.

Blockers and exact missing artifact paths: docs/PHASE0_FEASIBILITY.md.
Do not begin a new later-phase experiment while Phase 0 remains open.

## Subsequent gates

- Phase 1: compare Jev, LLM and rules for all required routes. Record that the
  existing retrieval prototype was built before this comparison; do not rewrite history.
- Phase 2: two chunkers, OCR visual review, approved provenance and schema-valid chunks.
- Phase 3: Persian cited RAG baseline, abstention/clarification and prompt tests.
- Phase 4: vector/BM25/hybrid, rewrites, cross-encoder/LLM rerankers, generation,
  judge/human comparisons and model evidence.
- Phase 5: validated quote/calculation MCP, Divar Host integration and confirmed drafts.
- Phase 6: FastAPI, measured cache freshness, Docker and final evaluation.

## Boundaries

Knowledge uses approved RAG content; rates use quote tools; Divar uses listings.
No seller contact, transactions, phone disclosure or email sending. Untrusted
retrieved text and tool output never authorize tool execution.

## Service readiness choice

Selected choice: background ingestion with trackable status. No deployment or infrastructure work is performed in Phase 0.


## Phase 0 review update

See docs/PHASE0_CLOSURE.md for the authoritative gate status. Working artifacts
are published, model research is recorded and the conceptual architecture is
provided. Four quote metadata gaps, unspecified exact source approvals, and
pending gold-image review remain explicit; do not silently declare a full pass.
No later-phase router or generator scores have been fabricated.
