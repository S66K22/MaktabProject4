# Phase 1 router comparison | 30 December 2026

Use **Jev 1.16** for Phase 2. Keep rules as a free baseline. Jev handled all five requests needing clarification and all five out-of-scope requests. It also cost less than Qwen. No router answered questions or ran tools.

| Router | v3 correct | v4 correct | v4 accuracy | Macro-F1 | Median ms | P95 ms | Total USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rules v1 | 36 | 36 | 97.30% | 0.9806 | 0.0143 | 0.4943 | 0 |
| Qwen3-30B-A3B-Instruct-2507 | 31 | 32 | 86.49% | 0.8475 | 1545 | 3468 | 0.00086862 |
| Jev 1.16 | 36 | 37 | 100% | 1.0000 | 773 | 2056 | 0.00045864 |

The two runs used the same 37 Persian development questions. Only the experiment name and RAG instructions changed. We added shop security, licenses, workshops, laboratory rules and professional duties, even without explicit gold or jewelry terms. Both models now send RET-Q006 about shop window protection to document search. Rules still reject it.

Qwen also fixed RET-Q007, RET-Q009 and SYS-010. It newly missed RET-Q010 (asked for details), RET-Q011 (rejected) and SYS-007 (selected quote too early). RET-Q005 and SYS-008 remained wrong. Neither model treated a Divar search as a market quote.

We revised the prompt after seeing these cases. Scores may change on new questions. The live runs overlapped, so network timing may vary. Search should check the retrieved text before answering. A correct route alone cannot establish that documents contain the answer.

See [predictions](phase-1-routes.csv), [metrics](phase-1-metrics.csv), [confusion counts](phase-1-confusion.csv) and [setup and reproduction commands](../docs/JEV_ROUTER_DESIGN.md). Use a fresh folder for a new paid run.

## Historical plain-text run

The following notes describe the earlier run. The CSV files now contain v4.


**27 December 2026 · In progress.** The rules picked the expected route for
36 of 37 cases. Qwen picked it for 27. Jev still needs a live run through OpenRouter. We cannot select a final router from this experiment.

These numbers describe the original plain-text Qwen run. The updated router
uses structured output and has only been tested offline. See the [updated setup](../docs/JEV_ROUTER_DESIGN.md).

## One example worth studying

**تو دیوار دستبند طلا پیدا کن.** means “Find a gold bracelet on Divar.”
The rules chose `clarify`. Qwen chose `divar`. The user left out the city,
so the useful next step is to ask **در کدام شهر؟** (“Which city?”).
Adding Tehran gives enough detail to choose the search path.
This test never ran a listing search.

## Results

| Method | Correct | Accuracy | Macro-F1 | Missing details spotted | Median time | 95th percentile | API cost (USD) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules v1 | 36/37 | 97.30% | 0.9806 | 5/5 | 0.0141 ms | 0.4096 ms | 0 |
| Qwen3-30B-A3B-Instruct-2507 | 27/37 | 72.97% | 0.7702 | 3/5 | 1,064.5 ms | 1,699.4 ms | 0.00075613 |
| Jev 1.16.0 | Pending | — | — | — | — | — | — |

- **Accuracy** is the fraction of cases where the chosen label was correct.
- **Macro-F1** gives each of the six labels the same weight. For each label,
  F1 is twice the correct matches divided by the number expected plus the
  number predicted. The final score is the average of those six scores.
  This matters because 20 cases ask for documents and only two ask for calculations.
- **Time** measures one decision. The median is the middle time. The 95th
  percentile is the 36th time when all 37 are sorted from fastest to slowest.
  Qwen includes network time. Local rules use only this computer.
- **Cost** sums OpenRouter's reported usage for 9,321 input and 86 output tokens.
  Tokens are small pieces of text. The cost excludes local computing and research.

## Where mistakes happened

Read each row across. It starts with the expected label and counts the choices
the method made. This table is called a **confusion matrix**.

| Method | Expected | rag | quote | calculate | divar | clarify | out_of_scope |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | rag | 19 | 0 | 0 | 0 | 0 | 1 |
| Rules | quote | 0 | 3 | 0 | 0 | 0 | 0 |
| Rules | calculate | 0 | 0 | 2 | 0 | 0 | 0 |
| Rules | divar | 0 | 0 | 0 | 2 | 0 | 0 |
| Rules | clarify | 0 | 0 | 0 | 0 | 5 | 0 |
| Rules | out_of_scope | 0 | 0 | 0 | 0 | 0 | 5 |
| Qwen | rag | 12 | 0 | 0 | 0 | 4 | 4 |
| Qwen | quote | 0 | 3 | 0 | 0 | 0 | 0 |
| Qwen | calculate | 0 | 0 | 2 | 0 | 0 | 0 |
| Qwen | divar | 0 | 0 | 0 | 2 | 0 | 0 |
| Qwen | clarify | 0 | 1 | 0 | 1 | 3 | 0 |
| Qwen | out_of_scope | 0 | 0 | 0 | 0 | 0 | 5 |

Both methods missed RET-Q006. The user asks about protective glass for a shop.
A trade notice covers it, but the question has no obvious gold-related keyword.
Qwen missed seven more document questions. It also chose `quote` for SYS-007
without a purity or market and `divar` for SYS-008 without a city. Neither method
treated the two complete listing requests as official market quotes.

RET-Q015 and RET-Q019 have identical text. Both need a document search.
Their document filters differ, so only one has a supported answer. The filters
were hidden. Qwen chose `clarify` once and `rag` once, even at temperature zero.
The saved results show the difference. They cannot establish its cause.

## How to interpret this run

The rules were written after inspecting these development cases. They have an
advantage on familiar wording. The next fair check is to freeze the methods
and try new questions, including other cities and paraphrases. The results here
do not establish how either method will handle unseen requests.

The [Phase 0 review](../docs/PHASE0_CLOSURE.md) still lists open source approvals.
The original retrieval prototype came before this comparison. No new crawl,
ingestion, price lookup, email action or marketplace search ran in this test.

## Setup and reproduction

We used [benchmark v1](../data/benchmark/benchmark_v1.jsonl) in file order.
From 44 cases we excluded one complete draft workflow (SYS-017) and six
simulated tool responses (SYS-019 through SYS-024). SYS-018 stays because it
asks for a draft without enough details and its first step is `clarify`.
That leaves 37 cases with 36 distinct question texts.

We used `rules-v1` and `qwen/qwen3-30b-a3b-instruct-2507` through OpenRouter,
one request per case, temperature 0, at most 16 output tokens, no examples or
conversation history. The provider can vary across calls. No invalid labels
were returned. Jev is configured for `jev-1.16.0` with one Choice question.

From the project folder, rerun the rules and score the saved model choices with

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.phase1 --experiment original_replay --saved reports/phase-1-routes.csv
```

The new files go to `outputs/phase1/original_replay/`. Local timings will change. See the
[router guide](../docs/JEV_ROUTER_DESIGN.md) for live runs and the
[model notes](../docs/MODEL_SELECTION.md) for the selection evidence.

Review the [individual choices](phase-1-routes.csv), [summary](phase-1-metrics.csv)
and [confusion matrix](phase-1-confusion.csv).
