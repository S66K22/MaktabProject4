# Model research and selection plan

Public primary sources were checked on 2026-12-24. Detailed records, limitations,
versions, reproduction setup and measured vs planned results are in
reports/model-benchmark-evidence.csv, using the required instructor CSV header.

## Decisions

Cohere embed-5-fast remains the provisional embedding baseline; Voyage-4 remains
a comparator. The saved controlled run supports ordering on 18 positive Persian
questions, not broad superiority. Both cover every gold group by rank 3.
Current API aliases do not identify immutable backend revisions.

Candidate pairwise reranker: BAAI/bge-reranker-v2-m3.
Candidate LLM reranker and generation baseline: Qwen3-8B.
Candidate judge: Qwen3-14B, with human-review agreement required.
Required classifier candidate: TypeSafe jev-1.16.0. The TypeSafe release identifies
this version; discover actual model availability before calling the API.
Do not confuse Jev's structured decisions with OpenRouter's Jev model router.

The shortlist is Phase 0 research, not final later-phase selection. Model cards
qualify as public evidence under the instructor's convention. Numeric public
benchmark values were not fabricated when none was extracted comparably. Vendor
workflow findings are labeled vendor evidence and not Persian route scores.

## Primary references

- https://openrouter.ai/cohere/embed-5-fast
- https://openrouter.ai/mongodb/voyage-4
- https://huggingface.co/BAAI/bge-reranker-v2-m3
- https://huggingface.co/Qwen/Qwen3-8B
- https://huggingface.co/Qwen/Qwen3-14B
- https://typesafe.ai/blog/jev-1-16
- https://evals.typesafe.ai/
- https://api.typesafe.ai/docs

## Controlled experiment plan

Phase 1 compares Jev, an LLM classifier and transparent rules on identical six-route
cases. Report accuracy, macro-F1, confusion matrix, ambiguous examples, p50/p95
latency and billed usage. Do not use raw confidence as calibrated probability.
Email draft is a Host workflow reported separately from this six-label comparison.

Phase 3 compares grounded Persian answers with fixed contexts and prompt settings.
Phase 4 holds corpus/benchmark and candidate pools fixed for rerankers and query
rewrites. Record nDCG/MRR with explicit relevance definitions, failure cases,
latency and cost. Judge/human disagreement is inspected, not averaged away.
No candidate model was downloaded or called during this research step.

Cost control: reuse saved vectors; use small predeclared experiments; log usage;
no large local model download without a practical memory budget. A laptop RTX
3050 is not assumed capable of full-precision 8B/14B inference. Provider prices
are access-date observations, not billing guarantees. Hold off final model
choices until the mandated project experiments are complete.
