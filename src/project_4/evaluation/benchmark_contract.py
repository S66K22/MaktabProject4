"""Shared development benchmark contracts; validation does not execute tools."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BenchmarkCase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    case_id: str = Field(min_length=1)
    benchmark_version: Literal["1.0"] = "1.0"
    split: Literal["development"] = "development"
    origin: Literal["existing_retrieval", "project_authored"]
    family_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    route: Literal[
        "rag", "quote", "calculate", "divar", "clarify", "out_of_scope", "email_draft"
    ]
    answerability: Literal[
        "supported",
        "unsupported",
        "needs_clarification",
        "tool_required",
        "confirmation_required",
    ]
    context: dict = Field(default_factory=dict)
    expected: dict
    retrieval_query_id: str | None = None
    retrieval_gold: dict | None = None

    @model_validator(mode="after")
    def consistent_labels(self):
        if self.route == "clarify" and self.answerability != "needs_clarification":
            raise ValueError("Clarification route requires needs_clarification")
        if (
            self.route == "email_draft"
            and self.answerability != "confirmation_required"
        ):
            raise ValueError("Draft cases require confirmation_required")
        if self.origin == "existing_retrieval" and (
            not self.retrieval_query_id or self.retrieval_gold is None
        ):
            raise ValueError("Imported cases must preserve retrieval IDs and gold")
        return self


def load_benchmark(path: Path) -> list[BenchmarkCase]:
    cases = [
        BenchmarkCase.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not cases or len({c.case_id for c in cases}) != len(cases):
        raise ValueError("Benchmark must be nonempty with unique case IDs")
    return cases


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    cases = load_benchmark(root / "data/benchmark/benchmark_v1.jsonl")
    print(f"Validated {len(cases)} development cases; no tools executed")
