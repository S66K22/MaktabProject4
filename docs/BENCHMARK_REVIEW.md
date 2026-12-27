# Phase 0 benchmark review

44 records pass the contract and uniqueness checks. All 20 imported records
preserve the original retrieval gold; every referenced location exists in the
64-chunk frozen corpus. Both authored calculation outputs were independently
recomputed with Decimal. New route labels and restrictions were reviewed against
the project scope; details are in reports/phase-0-benchmark-review.csv.

This is agent review, not independent human adjudication. Fifteen source-image
pages support the retrieval gold; full visual quote-by-quote review is still
pending and must be completed before strong retrieval-quality claims. The current
embedding result remains a provisional development finding.

Important evaluation boundaries:
- Synthetic tool outcomes are response-handling tests, not initial routing inputs.
  Exclude those cases from router scoring unless the same prior tool state is
  supplied identically to every classifier.
- Draft workflow cases are separate from the six required classifier labels.
- Corpus-unanswerable requests remain RAG requests with an abstention outcome.
- All data is development-only. No held-out accuracy can be claimed.
- Before splitting, group shared evidence and repeated questions; current
  family_id is a hint, not sufficient leakage prevention.

No model/router was executed and no tool action was authorized by this review.
