# Phase 1 · Choosing the next step

Start with [the hands-on notebook](../src/notebooks/01_router_basics.ipynb).
It runs locally and shows the reason behind each rule.

## What is a router?

A router reads a user's message and picks one label. The label tells the program
which part should handle the request next. Picking a label is called **classification**.

Imagine someone asks **قیمت طلا چنده؟** (“How much is gold?”). The word “gold”
identifies the topic. We still need the gold purity and market. The router
should choose `clarify`, so the assistant can ask **کدام عیار و کدام بازار؟**

| What the user asks | Label | What should happen next |
| --- | --- | --- |
| What does gold purity mean? | `rag` | Find a supporting passage, then answer with a source. |
| What is the price of 18-karat gold in Iran today? | `quote` | Check an approved source for the rate, unit and time. |
| How much are 2 grams at 5 million toman per gram? | `calculate` | Check the units, then multiply the numbers in code. |
| Find gold bracelets on Divar in Tehran. | `divar` | Check the filters and search for listings. Label prices as sellers' asking prices. |
| Find gold bracelets on Divar. | `clarify` | Ask which city to search. |
| Call the seller and buy the bracelet. | `out_of_scope` | Explain that seller contact and purchases are outside the project. |

### Where RAG and agents fit

**RAG** stands for retrieval-augmented generation. A search finds relevant text.
A language model uses that text to write an answer with a citation. For a question
about Notice 46, the router can choose `rag` before anyone knows whether that
notice contains the answer. If the search finds no support, the assistant should
say that it lacks evidence. This is different from declining a purchase.

An **agent** can decide what to do next after seeing a result. For instance,
a research agent could try a second search if the first passage misses a detail.
In a system with multiple agents, a program can assign different tasks to
different agents. A calculator can be a plain function.

In this exercise the program stops at the label. Each method makes its own
prediction. The methods never vote, call one another or perform the requested task.
The application still has to check permissions and required details before any tool runs.

## Three ways to pick a label

1. **Rules.** [Read the Python conditions](../src/project_4/routing/rules.py)
   from top to bottom. The first matching condition returns a label and a reason.
   The short lists of cities, products and phrases will miss some valid requests.
2. **Qwen.** LangChain sends the rules in a `SystemMessage` and the question in
   a `HumanMessage`. We ask for a single field such as `{"route": "rag"}`.
   Pydantic checks that the label is one of the six choices. We keep the original
   `AIMessage` to read token counts and cost. Each question starts a new conversation.
3. **Jev.** We use [OpenRouter's Decisions API](https://openrouter.ai/docs/guides/community/jev).
   The [TypeSafe Choice interface](https://docs.typesafe.ai/primitives/choice)
   lets us supply six options. We put the Persian request in `state` and the
   definitions in `criteria`. We read the selected `choice`. A confidence score
   of 0.9 would need testing before we could say it means 90% accuracy here.

The [model code](../src/project_4/routing/models.py) gives Qwen and Jev the
same question and definitions. The [comparison code](../src/project_4/evaluation/phase1.py)
keeps the expected label, reference answer, document text and case ID out of the
model inputs. It compares each prediction with the expected label afterwards.

## Run it from the project folder

This command runs the local rules in a new folder called `outputs/phase1/practice/`.

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.phase1 --experiment practice
```

This command adds the saved Qwen predictions without making a paid request.

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.phase1 --experiment original_replay --saved reports/phase-1-routes.csv
```

### Optional paid comparisons

Both models use `OPENROUTER_API_KEY` in the ignored `.env` file. Keep the key
private. Only run these commands if you want to pay for new predictions.
The original Qwen results used plain text. The new comparison uses structured
output. Choose a name such as `v3` or `persian_prompt`. The program creates a
folder under `outputs/phase1/` or the base directory you give to `--output`.
It saves `config.json`, the reports, and one checkpoint per live model
(`qwen.csv` or `jev.csv`). Repeating a command resumes that model. Completed
models in the same folder automatically appear in the comparison.

The program compares the saved prompts, models, settings, schema, rules and
benchmark before reusing results. Choose a fresh name when these change.
Use a separate name for `--saved` replays. A replay tracks the source CSV
by its hash because the original prompt may be unknown. Older checkpoints
outside named folders are never reused automatically.

To run Qwen with `OPENROUTER_API_KEY` on a new machine, run

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.phase1 --experiment v4 --live qwen
```

Then include Jev alongside the new Qwen results with

```powershell
.venv/Scripts/python.exe -m project_4.evaluation.phase1 --experiment v4 --live jev
```

See the [measured results and mistakes](../reports/phase-1.md). Jev selected the expected route on all 37 development cases in v4.
