# Model research and selection plan

## Router choice for Phase 2

Use Jev 1.16 with the broader v4 document description. It scored 37/37, ahead of local rules (36) and Qwen (32). Keep rules as the free baseline. The same questions informed the prompt change, so test new wording before deployment. See the [comparison](../reports/phase-1.md).

## Historical Phase 1 router update · 27 December 2026

The [first comparison](../reports/phase-1.md) uses 37 Persian requests. We test
one decision per request. A model only chooses which step to take next.

| Candidate | Why try it? | What we measured here |
| --- | --- | --- |
| Rules v1 | Each decision has a short reason a learner can trace in Python. | 36/37 correct. We saw these cases while writing the rules. |
| Qwen3-30B-A3B-Instruct-2507 | A multilingual model that can follow a short instruction and output a label. | 27/37 correct. It missed eight document questions and two requests that needed clarification. |
| Jev 1.16.0 | The task has six choices. Jev lets us supply them directly. | Pending live test through OpenRouter. The client has only been checked with sample responses. |

### Why test Jev?

[TypeSafe's model specifications](https://docs.typesafe.ai/models) list the
fixed version `jev-1.16.0`. A [Choice question](https://docs.typesafe.ai/primitives/choice)
returns one of the supplied labels. This makes its output easy to check.
Choosing a valid label can still be a mistake.

In an [independent study of Jev 1.13.0](https://arxiv.org/html/2609.37647v2),
the model correctly classified 89.5% of CLINC150 requests and 79.7% of Banking77
requests. Both tests ask what a user wants. They use different labels and an
older version of Jev. Neither score measures Persian routing for this project.
We will compare the fixed 1.16.0 version on the same questions as Qwen and rules.
Both clients now read costs from OpenRouter. The saved Qwen scores predate the change to structured output.

### Why test Qwen?

The [Qwen model card](https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507)
reports 84.7 on IFEval, a test of following instructions. Our task requires
one exact label. The [OpenRouter listing](https://openrouter.ai/qwen/qwen3-30b-a3b-instruct-2507)
offers a hosted multilingual model, so this test required no local model download.
The [8B listing](https://openrouter.ai/qwen/qwen3-8b) showed no available provider
when checked. The 8B candidate below remains a separate proposal for later phases.
The CSV records the cost from [OpenRouter usage](https://openrouter.ai/docs/cookbook/administration/usage-accounting).

## Phase 0 research · 24 December 2026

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
