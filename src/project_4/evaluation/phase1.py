"""Compare how routers classify the same Persian questions."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from math import ceil
from pathlib import Path
from time import perf_counter_ns

import requests

from project_4.evaluation.benchmark_contract import load_benchmark
from project_4.routing import ROUTES, models, rules
from project_4.routing.models import JEV, QWEN, model_router
from project_4.routing.rules import route_by_rules

ROOT = Path(__file__).resolve().parents[3]
BENCHMARK = ROOT / "data/benchmark/benchmark_v1.jsonl"
OUTPUT = ROOT / "outputs/phase1"
MODELS = {"rules": "rules-v1", "qwen": QWEN, "jev": JEV}


def routing_cases():
    # A simulated tool result belongs to a later step. The router sees the question first.
    cases = [
        case
        for case in load_benchmark(BENCHMARK)
        if case.route != "email_draft" and "simulated_tool_result" not in case.context
    ]
    if {case.route for case in cases} != set(ROUTES):
        raise ValueError("The benchmark must cover all six routes.")
    return cases


def measure(name, classify, case):
    start = perf_counter_ns()
    decision = classify(case.query)
    elapsed_ms = (perf_counter_ns() - start) / 1_000_000
    return {
        "router": name,
        "model": MODELS[name],
        "checked_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "case_id": case.case_id,
        "question": case.query,
        "expected": case.route,
        "predicted": decision.route,
        "correct": case.route == decision.route,
        "reason": decision.reason,
        "latency_ms": f"{elapsed_ms:.6f}",
        "input_tokens": decision.input_tokens,
        "output_tokens": decision.output_tokens,
        "cost_usd": decision.cost_usd,
    }


def read_saved(path, name, cases):
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = [row for row in csv.DictReader(file) if row["router"] == name]
    if len(rows) > len(cases):
        raise ValueError("Too many saved predictions.")
    for row, case in zip(rows, cases):
        if (
            row["model"] != MODELS[name]
            or row["case_id"] != case.case_id
            or row["question"] != case.query
            or row["expected"] != case.route
            or row["predicted"] not in (*ROUTES, "invalid")
            or row["correct"] != str(row["predicted"] == case.route)
        ):
            raise ValueError(f"Saved result does not match {case.case_id}.")
    return rows


def experiment_folder(output, experiment):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", experiment):
        raise ValueError(
            "Use letters, numbers, underscores or hyphens for the experiment name."
        )
    folder = output / experiment
    if folder.resolve().parent != output.resolve():
        raise ValueError("Experiment must stay inside the output folder.")
    return folder


def check_config(folder, cases, saved=None):
    """Keep the settings that produced these predictions, without any API keys."""
    config = {
        "experiment": folder.name,
        "benchmark_version": cases[0].benchmark_version,
        "benchmark_sha256": hashlib.sha256(BENCHMARK.read_bytes()).hexdigest(),
        "case_ids": [case.case_id for case in cases],
        "rules": MODELS["rules"],
        "rules_sha256": hashlib.sha256(Path(rules.__file__).read_bytes()).hexdigest(),
    }
    if saved:
        # A previous CSV may have used a different prompt or model configuration.
        config["replayed_csv_sha256"] = hashlib.sha256(saved.read_bytes()).hexdigest()
    else:
        config["qwen"] = {
            "model": QWEN,
            "system_prompt": models.qwen_messages("")[0].content,
            "settings": models.QWEN_SETTINGS,
            "structured_output": models.OUTPUT_SETTINGS,
            "schema": models.RouteResponse.model_json_schema(),
        }
        config["jev"] = models.jev_request("{question}")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "config.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != config:
            raise ValueError(
                "Experiment settings changed. Choose a new --experiment name."
            )
    elif any(folder.iterdir()):
        raise ValueError(
            "Missing config.json in a nonempty folder. Choose a new --experiment name."
        )
    else:
        with path.open("x", encoding="utf-8") as file:
            json.dump(config, file, ensure_ascii=False, indent=2)


def run_live(name, cases, folder):
    """Keep each result immediately so a stopped run can reuse completed calls."""
    check_config(folder, cases)
    path = folder / f"{name}.csv"
    saved = read_saved(path, name, cases) if path.exists() else []
    if len(saved) == len(cases):
        return saved
    with (
        requests.Session() as session,
        path.open("a", encoding="utf-8", newline="") as file,
    ):
        classify = model_router(MODELS[name], session)
        for index, case in enumerate(cases[len(saved) :], start=len(saved) + 1):
            row = measure(name, classify, case)
            writer = csv.DictWriter(file, fieldnames=row)
            if index == 1:
                writer.writeheader()
            writer.writerow(row)
            file.flush()
            print(
                f"{name} {index}/{len(cases)}  {case.case_id}  {row['predicted']}",
                flush=True,
            )
    return read_saved(path, name, cases)


def summarize(rows):
    """Count every attempt, including answers that were not valid labels."""
    counts = Counter((row["expected"], row["predicted"]) for row in rows)
    correct = sum(counts[label, label] for label in ROUTES)
    f1_scores = []
    matrix = []
    for label in ROUTES:
        actual = sum(row["expected"] == label for row in rows)
        predicted = sum(row["predicted"] == label for row in rows)
        if not actual:
            raise ValueError(f"No test cases for {label}.")
        # F1 gives credit for finding the right cases and avoiding false matches.
        f1_scores.append(2 * counts[label, label] / (actual + predicted))
        matrix.append(
            {
                "router": rows[0]["router"],
                "expected": label,
                **{choice: counts[label, choice] for choice in (*ROUTES, "invalid")},
            }
        )

    times = sorted(float(row["latency_ms"]) for row in rows)
    costs = [row["cost_usd"] for row in rows]
    cost_known = all(cost not in (None, "") for cost in costs)
    name = rows[0]["router"]
    metrics = {
        "router": name,
        "model": rows[0]["model"],
        "first_case_utc": rows[0]["checked_utc"],
        "cases": len(rows),
        "correct": correct,
        "accuracy": round(correct / len(rows), 6),
        "macro_f1": round(sum(f1_scores) / len(ROUTES), 6),
        "clarify_correct": counts["clarify", "clarify"],
        "clarify_cases": sum(row["expected"] == "clarify" for row in rows),
        "p50_ms": times[ceil(0.50 * len(rows)) - 1],
        "p95_ms": times[ceil(0.95 * len(rows)) - 1],
        "cost_usd": sum(Decimal(cost) for cost in costs) if cost_known else None,
        "cost_basis": ("local" if name == "rules" else "OpenRouter usage")
        if cost_known
        else "unknown",
    }
    return metrics, matrix


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def compare(output, live=None, saved=None):
    cases = routing_cases()
    if live and saved:
        raise ValueError("Replay saved results separately from live experiments.")
    check_config(output, cases, saved)
    runs = {"rules": [measure("rules", route_by_rules, case) for case in cases]}
    if saved:
        for name in ("qwen", "jev"):
            rows = read_saved(saved, name, cases)
            if rows:
                runs[name] = rows
        if len(runs) == 1:
            raise ValueError("The saved CSV contains no Qwen or Jev results.")
    else:
        for name in ("qwen", "jev"):
            path = output / f"{name}.csv"
            if name == live:
                runs[name] = run_live(name, cases, output)
            elif path.exists():
                rows = read_saved(path, name, cases)
                if len(rows) == len(cases):
                    runs[name] = rows
                else:
                    print(f"Skipping unfinished {name} run. Resume with --live {name}.")

    predictions, metrics, confusion = [], [], []
    for name, rows in runs.items():
        if len(rows) != len(cases):
            raise ValueError(f"Incomplete run for {name}. Need all {len(cases)} cases.")
        summary, matrix = summarize(rows)
        predictions.extend(rows)
        metrics.append(summary)
        confusion.extend(matrix)
        print(
            f"{name} got {summary['correct']} of {len(rows)} right. Macro-F1 {summary['macro_f1']}"
        )
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "phase-1-routes.csv", predictions)
    write_csv(output / "phase-1-metrics.csv", metrics)
    write_csv(output / "phase-1-confusion.csv", confusion)
    print(f"Reports saved in {output}")


# python -m project_4.evaluation.phase1 --experiment v3 --live qwen
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--experiment", required=True, help="Name of the experiment folder."
    )
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--saved", type=Path, help="Reuse a previous routes CSV.")
    parser.add_argument("--live", choices=("jev", "qwen"), help="Call one paid model.")
    args = parser.parse_args()
    try:
        compare(experiment_folder(args.output, args.experiment), args.live, args.saved)
    except ValueError as error:
        parser.error(str(error))
