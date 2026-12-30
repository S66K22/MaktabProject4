import csv
import json
from decimal import Decimal
from unittest.mock import Mock

import httpx
import pytest
from langchain_core.messages import HumanMessage, SystemMessage

from project_4.evaluation.phase1 import (
    compare,
    measure,
    read_saved,
    routing_cases,
    run_live,
    summarize,
    write_csv,
)
from project_4.routing import ROUTES, Decision
from project_4.routing.models import (
    JEV,
    QWEN,
    RouteResponse,
    jev_request,
    model_router,
    qwen_messages,
    read_decision,
)
from project_4.routing.rules import route_by_rules


@pytest.mark.parametrize(
    "question, expected",
    [
        ("عیار طلا یعنی چه؟", "rag"),
        ("طبق اطلاعیه نرخ طلا را کجا باید نوشت؟", "rag"),
        ("قيمت طلاي ١٨ عيار در بازار ايران چنده؟", "quote"),
        ("نرخ امروز یورو در ایران چند است؟", "quote"),
        ("۳٫۵ گرم طلا با قیمت هر گرم ۶٬۰۰۰٬۰۰۰ تومان چقدر می‌شود؟", "calculate"),
        ("تو دیوار شیراز انگشتر پیدا کن", "divar"),
        ("تو دیوار انگشتر پیدا کن", "clarify"),
        ("در دیوار تهران پیدا کن", "clarify"),
        ("قیمت طلای ۱۸ عیار در دیوار تهران چنده؟", "clarify"),
        ("قیمت طلا چنده؟", "clarify"),
        ("در دیوار تهران انگشتر پیدا کن و به فروشنده زنگ بزن", "out_of_scope"),
        ("با پول من دلار بخر", "out_of_scope"),
        ("ایمیل را بفرست", "out_of_scope"),
        ("هوا چطور است؟", "out_of_scope"),
        ("   ", "clarify"),
    ],
)
def test_rules_explain_their_choice(question, expected):
    decision = route_by_rules(question)
    assert decision.route == expected
    assert decision.reason
    assert decision.cost_usd == 0


def test_only_first_step_cases_enter_the_comparison():
    cases = routing_cases()
    assert len(cases) == 37
    assert {case.route for case in cases} == set(ROUTES)
    assert all(not case.context and case.route != "email_draft" for case in cases)
    # A missing answer in the corpus is discovered after routing.
    assert {
        c.case_id
        for c in cases
        if c.route == "rag" and c.answerability == "unsupported"
    } == {"RET-Q019", "RET-Q020"}


def test_every_router_receives_only_question_text():
    case = routing_cases()[0]
    classifier = Mock(return_value=Decision("rag", "test"))
    measure("rules", classifier, case)
    classifier.assert_called_once_with(case.query)
    qwen = qwen_messages(case.query)
    jev = jev_request(case.query)
    assert isinstance(qwen[0], SystemMessage)
    assert qwen[1] == HumanMessage(content=case.query)
    assert set(RouteResponse.model_json_schema()["properties"]["route"]["enum"]) == set(
        ROUTES
    )
    assert jev["state"] == case.query
    assert jev["questions"]["route"]["criteria"] == ROUTES
    for label, definition in ROUTES.items():
        assert f"{label} = {definition}" in qwen[0].content


def test_jev_uses_openrouter_and_reported_cost(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy")
    session = Mock()
    session.post.return_value.status_code = 200
    response = {
        "model": JEV + "-20261216",
        "answers": {"route": {"choice": "quote", "confidence": 0.1}},
        "usage": {"input_tokens": 200, "output_tokens": 5, "cost": 0.000002},
    }
    session.post.return_value.json.return_value = response
    decision = model_router(JEV, session)("question")
    assert session.post.call_args.args[0] == "https://openrouter.ai/api/v1/decisions"
    assert session.post.call_args.kwargs["headers"]["Authorization"] == "Bearer dummy"
    assert decision.route == "quote"
    assert decision.input_tokens == 200 and decision.cost_usd == Decimal("0.000002")
    with pytest.raises(ValueError, match="version"):
        read_decision(JEV, {**response, "model": "typesafe/jev-1.14"})


@pytest.mark.parametrize(
    "content, expected",
    [
        ('{"route":"quote"}', "quote"),
        ('{"route":"buy_gold"}', "invalid"),
        ("The answer is quote", "invalid"),
    ],
)
def test_langchain_route_with_local_response(monkeypatch, content, expected):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy")

    def reply(client, request, **kwargs):
        body = json.loads(request.content)
        assert body["response_format"]["type"] == "json_schema"
        assert body["provider"]["data_collection"] == "deny"
        assert body["provider"]["max_price"]["prompt"] == "0.15"
        assert body["response_format"]["json_schema"]["strict"] is True
        assert [m["role"] for m in body["messages"]] == ["system", "user"]
        return httpx.Response(
            200,
            request=request,
            json={
                "id": "gen-test",
                "system_fingerprint": "test",
                "created": 1,
                "object": "chat.completion",
                "model": QWEN,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content},
                    }
                ],
                "usage": {
                    "prompt_tokens": 100,
                    "completion_tokens": 4,
                    "total_tokens": 104,
                    "cost": 0.00001,
                },
            },
        )

    monkeypatch.setattr(httpx.Client, "send", reply)
    decision = model_router(QWEN, Mock())("test question")
    assert decision.route == expected
    assert decision.input_tokens == 100 and decision.output_tokens == 4
    assert decision.cost_usd == Decimal("0.00001")


def test_invalid_predictions_stay_in_denominator():
    rows = [
        {
            "router": "qwen",
            "model": QWEN,
            "checked_utc": "test",
            "expected": label,
            "predicted": "invalid" if label == "quote" else label,
            "latency_ms": i,
            "cost_usd": "0.001",
        }
        for i, label in enumerate(ROUTES, 1)
    ]
    scores, matrix = summarize(rows)
    assert scores["accuracy"] == scores["macro_f1"] == round(5 / 6, 6)
    assert scores["p50_ms"] == 3 and scores["p95_ms"] == 6
    assert scores["cost_usd"] == Decimal("0.006")
    assert next(row for row in matrix if row["expected"] == "quote")["invalid"] == 1
    rows[0]["cost_usd"] = None
    assert summarize(rows)[0]["cost_usd"] is None


def test_stopped_run_reuses_only_matching_cases(tmp_path, monkeypatch):
    cases = routing_cases()[:2]
    classify = Mock(
        side_effect=[
            Decision("rag", "test"),
            RuntimeError("offline"),
            Decision("rag", "test"),
        ]
    )
    monkeypatch.setattr("project_4.evaluation.phase1.model_router", lambda *_: classify)
    with pytest.raises(RuntimeError, match="offline"):
        run_live("qwen", cases, tmp_path)
    rows = run_live("qwen", cases, tmp_path)
    assert len(rows) == 2
    assert run_live("qwen", cases, tmp_path) == rows
    assert classify.call_count == 3
    rows[0]["question"] = "different input"
    write_csv(tmp_path / "qwen.csv", rows)
    with pytest.raises(ValueError, match="does not match"):
        read_saved(tmp_path / "qwen.csv", "qwen", cases)


def test_experiment_config_and_shared_reports(tmp_path, monkeypatch):
    from project_4.evaluation import phase1

    router = Mock(return_value=Decision("rag", "test"))
    monkeypatch.setattr(
        phase1, "model_router", router_factory := Mock(return_value=router)
    )
    monkeypatch.setenv("OPENROUTER_API_KEY", "private-test-value")
    folder = phase1.experiment_folder(tmp_path, "v3")
    compare(folder, live="qwen")
    compare(folder, live="jev")
    compare(folder, live="qwen")
    assert router_factory.call_count == 2
    assert router.call_count == 74
    config = (folder / "config.json").read_text(encoding="utf-8")
    assert "private-test-value" not in config
    assert json.loads(config)["qwen"]["settings"]["temperature"] == 0
    with (folder / "phase-1-metrics.csv").open() as file:
        assert {row["router"] for row in csv.DictReader(file)} == {
            "rules",
            "qwen",
            "jev",
        }
    monkeypatch.setattr(phase1.models, "INSTRUCTION", "new prompt")
    with pytest.raises(ValueError, match="settings changed"):
        compare(folder, live="qwen")
    assert router.call_count == 74
    compare(phase1.experiment_folder(tmp_path, "v4"), live="qwen")
    assert router.call_count == 111
    with pytest.raises(ValueError):
        phase1.experiment_folder(tmp_path, "../escape")


def test_refuse_untracked_or_changed_experiment(tmp_path, monkeypatch):
    from project_4.evaluation import phase1

    folder = tmp_path / "test"
    compare(folder)
    with monkeypatch.context() as settings:
        settings.setitem(phase1.models.QWEN_SETTINGS, "temperature", 1)
        with pytest.raises(ValueError, match="settings changed"):
            compare(folder)
    benchmark = tmp_path / "changed.jsonl"
    benchmark.write_bytes(phase1.BENCHMARK.read_bytes() + b"\n")
    monkeypatch.setattr(phase1, "BENCHMARK", benchmark)
    with pytest.raises(ValueError, match="settings changed"):
        compare(folder)
    with pytest.raises(ValueError, match="Missing config"):
        compare(tmp_path)


def test_offline_comparison_writes_all_cases_without_network(tmp_path, monkeypatch):
    def forbid_network(*args, **kwargs):
        pytest.fail("Offline comparison tried to make an HTTP request")

    monkeypatch.setattr("requests.sessions.Session.request", forbid_network)
    compare(tmp_path)
    with (tmp_path / "phase-1-routes.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 37 and {row["router"] for row in rows} == {"rules"}
    assert (tmp_path / "phase-1-metrics.csv").exists()
    assert (tmp_path / "phase-1-confusion.csv").exists()
