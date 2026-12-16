"""Offline regression tests for the shared parser and ESTJT/TGJU additions."""

from decimal import Decimal
from unittest.mock import Mock

import pytest
import requests

from project_4.tools import abstract_base_parser_class as base
from project_4.tools.estjt_rate_extractor import ESTJT_URL, ESTJTParser
from project_4.tools.rate_extractor import TGJUHtmlParser

ESTJT_FILE = base.FIXTURE_NAMES["gold-coin"]
COIN_FILE = base.FIXTURE_NAMES["coin"]
COIN_URL = base.FIXTURE_SOURCES[COIN_FILE]
GOLD_URL = base.FIXTURE_SOURCES[base.FIXTURE_NAMES["gold"]]


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(
        base.requests, "get", Mock(side_effect=AssertionError("Unmocked HTTP"))
    )


def fetch(monkeypatch, html):
    body = (
        '<html><head><meta charset="utf-8"></head><body>' + html + "</body></html>"
    ).encode()
    get = Mock(return_value=Mock(content=body))
    monkeypatch.setattr(base.requests, "get", get)
    return get


def row(name, price):
    return f"<tr><th>{name}</th><td>{price}</td><td>change</td></tr>"


def section(asset, rows, title, stamp):
    return (
        f'<div class="instant-price instant-price-{asset}"><header><h2>{title}</h2></header>'
        f"<table><thead><tr><th>نام</th><th>قیمت</th></tr></thead><tbody>{rows}</tbody></table>"
        f'<p class="text-center mt-4 mb-0">{stamp}</p></div>'
    )


def complete_page():
    gold = (
        row("انس طلا", "$۲٬۳۴۵٫۷۵")
        + row("مظنه تهران", "۱۰۰")
        + row("طلا ۱۸ عیار", "۲۰۰")
        + row("طلای ۲۴ عیار", "۳۰۰")
    )
    coin = "".join(
        row(name, "۴۰۰")
        for name in ("سکه طرح جدید", "سکه طرح قدیم", "نیم سکه", "ربع سکه", "سکه گرمی")
    )
    return section("gold", gold, "طلا", "زمان طلا") + section(
        "coin", coin, "سکه", "زمان سکه"
    )


def test_abstract_contract():
    with pytest.raises(TypeError):
        base.BaseParser()


def test_estjt_all_quotes_and_provenance(tmp_path, monkeypatch):
    p = ESTJTParser(tmp_path)
    get = fetch(
        monkeypatch, complete_page() + "<table>" + row("انس طلا", "999") + "</table>"
    )
    quotes = p.read_table(ESTJT_URL, ESTJT_FILE, 3)
    assert len(quotes) == len(p.records) == 9
    assert p.errors == []
    assert len({q.instrument_id for q in quotes}) == 9
    assert sum(q.asset == "coin" for q in quotes) == 5
    q = quotes[0]
    assert (q.asset, q.amount, q.currency, q.unit, q.source_label) == (
        "gold",
        Decimal("2345.75"),
        "دلار",
        "انس",
        "انس طلا",
    )
    assert all(
        q.source_time_raw == ("زمان سکه" if q.asset == "coin" else "زمان طلا")
        for q in quotes
    )
    assert all(q.table_name == ("سکه" if q.asset == "coin" else "طلا") for q in quotes)
    assert all(str(q.source_url) == ESTJT_URL and q.mode == "live" for q in quotes)
    get.assert_called_once_with(ESTJT_URL, timeout=3)


@pytest.mark.parametrize("bad", ["---", "0", "-1", "NaN", "Infinity"])
def test_estjt_bad_row_does_not_block_valid_duplicate(tmp_path, monkeypatch, bad):
    p = ESTJTParser(tmp_path)
    fetch(
        monkeypatch,
        section(
            "gold",
            row("انس طلا", bad)
            + row("انس طلا", "$100")
            + row("انس طلا", "$200")
            + row("طلا ۱۸ عیار", "300"),
            "gold",
            "time",
        ),
    )
    quotes = p.read_table(ESTJT_URL, ESTJT_FILE)
    assert [q.amount for q in quotes] == [Decimal(100), Decimal(300)]
    assert len([e for e in p.errors if e["reason"] == "invalid_row"]) == 2
    assert any(
        e["reason"] == "missing_table" and e["table"] == "coin" for e in p.errors
    )
    assert any(e["reason"] == "missing_instrument" for e in p.errors)


def test_estjt_two_columns_and_incomplete_row(tmp_path, monkeypatch):
    p = ESTJTParser(tmp_path)
    rows = "<tr><th>انس طلا</th></tr><tr><th>طلا ۱۸ عیار</th><td>123</td></tr>"
    fetch(monkeypatch, section("gold", rows, "gold", "time"))
    (q,) = p.read_table(ESTJT_URL, ESTJT_FILE)
    assert q.amount == Decimal(123)
    assert any(
        e["reason"] == "invalid_row" and e["instrument_id"] == "gold_ounce"
        for e in p.errors
    )


def test_estjt_rejects_tgju_and_resets_state(tmp_path):
    p = ESTJTParser(tmp_path)
    p.records = [1]
    p.errors = [2]
    with pytest.raises(ValueError, match="Unsupported market"):
        p.read_table(GOLD_URL, base.FIXTURE_NAMES["gold"])
    assert p.records == p.errors == []
    base.requests.get.assert_not_called()


def test_tgju_rejects_estjt(tmp_path):
    with pytest.raises(ValueError, match="Unsupported market"):
        TGJUHtmlParser(tmp_path).read_table(ESTJT_URL, ESTJT_FILE)
    base.requests.get.assert_not_called()


def test_estjt_fixture_roundtrip_and_checksum(tmp_path, monkeypatch):
    p = ESTJTParser(tmp_path)
    fetch(monkeypatch, complete_page())
    live = p.read_table(ESTJT_URL, ESTJT_FILE)
    monkeypatch.setattr(base.requests, "get", Mock(side_effect=requests.Timeout()))
    saved = p.read_table(ESTJT_URL, ESTJT_FILE)
    assert len(saved) == 9 and all(q.mode == "fixture" for q in saved)
    assert [q.retrieval_timestamp for q in saved] == [
        q.retrieval_timestamp for q in live
    ]
    (tmp_path / ESTJT_FILE).write_bytes(b"<html>changed</html>")
    with pytest.raises(ValueError, match="checksum"):
        p.read_table(ESTJT_URL, ESTJT_FILE)


def test_tgju_cash_and_retail_same_instrument(tmp_path, monkeypatch):
    p = TGJUHtmlParser(tmp_path)
    (tmp_path / "coin1.json").write_text(
        '{"currency":"IRR","unit":"piece"}', encoding="utf-8"
    )

    def table(title, price):
        return (
            f'<table class="data-table market-table"><thead><tr><th>{title}</th><th>قیمت زنده</th><th>زمان</th></tr></thead>'
            f'<tbody><tr data-market-row="coin1"><th>سکه</th><td>{price}</td><td>12:00</td></tr></tbody></table>'
        )

    fetch(monkeypatch, table("قیمت نقدی", "100") + table("قیمت تک فروشی", "110"))
    quotes = p.read_table(COIN_URL, COIN_FILE)
    assert len(quotes) == 2 and p.errors == []
    assert all(q.asset == "coin" for q in quotes)
    assert [q.amount for q in quotes] == [Decimal(100), Decimal(110)]


@pytest.mark.parametrize(
    ("price", "expected", "currency"),
    [
        ("108٫750٫000", "108750000", "تومان"),
        ("۱۰۸٫۷۵۰٫۰۰۰", "108750000", "تومان"),
        ("108٫750", "108750", "تومان"),
        ("108٬750٬000", "108750000", "تومان"),
        ("108,750,000", "108750000", "تومان"),
        ("108750000", "108750000", "تومان"),
        ("$۲٬۳۴۵٫۷۵", "2345.75", "دلار"),
        ("$108٫750", "108.750", "دلار"),
        ("$108٫750٫000", "108750000", "دلار"),
        ("108٫75", "108.75", "تومان"),
    ],
)
def test_estjt_source_price_formats(tmp_path, monkeypatch, price, expected, currency):
    p = ESTJTParser(tmp_path)
    fetch(monkeypatch, section("gold", row("انس طلا", price), "gold", "time"))
    (q,) = p.read_table(ESTJT_URL, ESTJT_FILE)
    assert q.amount == Decimal(expected)
    assert q.currency == currency
    assert not any(e["reason"] == "invalid_row" for e in p.errors)


@pytest.mark.parametrize("bad", ["108٫75٫000", "108٫750٫00", "108٫٫000"])
def test_estjt_malformed_grouping_does_not_block_next_row(tmp_path, monkeypatch, bad):
    p = ESTJTParser(tmp_path)
    fetch(
        monkeypatch,
        section(
            "coin",
            row("سکه طرح جدید", bad) + row("نیم سکه", "50٫000٫000"),
            "coin",
            "time",
        ),
    )
    (q,) = p.read_table(ESTJT_URL, ESTJT_FILE)
    assert q.amount == Decimal("50000000")
    assert any(
        e["reason"] == "invalid_row" and e["instrument_id"] == "coin_new"
        for e in p.errors
    )
