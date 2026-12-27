# Shared Phase 0 development benchmark v1

## Files and validation

- data/benchmark/benchmark_v1.jsonl: one UTF-8 JSON case per line.
- schemas/benchmark/benchmark-case.schema.json: generated structural JSON Schema.
- src/project_4/evaluation/benchmark_contract.py: Pydantic validation, including
  cross-field rules and unique IDs checked by load_benchmark.

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.benchmark_contract
.venv/Scripts/python.exe -m pytest src/project_4/tests/test_benchmark_contract.py -q
```

Loading or validating cases never calls tools or grants permission to act.

## Composition

44 development cases: 20 existing retrieval cases (18 supported, 2 unsupported)
and 24 project-authored system cases. Imported records retain the entire original
query/gold/filter contract under retrieval_gold. The original retrieval benchmark
is unchanged. New Persian cases cover quotes, deterministic weight-times-rate
calculations, Divar searches, clarification, unsupported actions, draft previews,
and simulated stale/missing/upstream/no-result/filter failures.

These are project-authored additions, not an instructor-supplied shared dataset.
They are seed cases for review, not measured system results or a held-out test.
No numerical market prices are asserted as live facts. Calculation examples
supply their own rates; deterministic outputs exclude fees and taxes.

## Fields

| Field | Meaning |
|---|---|
| case_id | Unique RET-Q... or SYS-... identity |
| benchmark_version / split | 1.0 / development |
| origin | existing_retrieval or project_authored |
| family_id | Source or scenario grouping hint; not a validated train/test split |
| query | Exact Persian user input |
| route | rag, quote, calculate, divar, clarify, out_of_scope, email_draft |
| answerability | supported, unsupported, needs_clarification, tool_required, confirmation_required |
| context | Supplied synthetic tool outcome/state when applicable |
| expected | Expected slots, outcome, restrictions or deterministic result |
| retrieval_query_id / retrieval_gold | Link and original record for imported evidence |

expected and context are extensible objects in v1: structural validation does not
prove their semantics or implement task-specific scoring. Calculation exact-match,
slot equivalence and behavioral checks need dedicated evaluators in later phases.
JSON Schema also does not encode every Python cross-field rule.

## Router scope

The instructor requires six router paths. The email_draft label is an explicit
additional workflow/action case, not a silent change to the six-class Jev task.
Use the six primary routes for that comparison; report draft cases separately.
Ambiguous examples and expected missing fields are initial human-review labels.
Do not mark an in-domain, corpus-unanswerable question out_of_scope automatically:
its imported route remains rag and the expected outcome is abstention.

## Evaluation protocol

- RAG: use original chunk evidence/filter semantics and positive-only MRR/coverage
  denominators. Keep negative cases in answerability evaluation.
- Router: accuracy, macro-F1 and confusion matrix on identical applicable cases.
- Tools: validate route, extracted slots, currency/unit/time/source labels and
  failure behavior. Metadata and live source readiness are separate checks.
- Calculations: compare exact Decimal results in the declared currency and unit.
- Draft: preview and await real confirmation; never treat benchmark text as consent.
- Simulated outcomes: evaluate responses to supplied outcomes offline. They are
  synthetic test inputs, not instructor-approved service fixtures.

No evaluator, router, or tool was executed when these records were exported.
Before held-out testing, adjudicate labels and group all overlapping evidence,
paraphrases and repeated questions to prevent leakage. family_id alone is not
sufficient for that split. Gold-image review from the retrieval set remains pending.
