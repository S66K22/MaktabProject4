import json
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock

import pytest
import requests

from project_4.tools.rate_extractor import TABLES, HtmlParse

STAMP = datetime(2026, 12, 13, tzinfo=timezone.utc)


def table(name, instrument="geram24", price="۱۲۳٬۴۵۶"):
    return f"""<table class="data-table market-table"><thead><tr><th>{name}</th>
    <th>قیمت زنده</th><th>زمان</th></tr></thead><tbody><tr data-market-row="{instrument}">
    <th>طلای ۲۴ عیار</th><td>{price}</td><td>۱۹:۰۰:۰۰</td></tr></tbody></table>"""


@pytest.fixture
def parser(tmp_path):
    p = HtmlParse(fixture_path=tmp_path / "prices.html")
    p.retrieval_timestamp = STAMP
    (tmp_path / "geram24.json").write_text(
        json.dumps({"currency": "IRR", "unit": "gram"}), encoding="utf-8"
    )
    return p


def parse(p, html):
    p.content = html.encode()
    p.create_soup()
    return p.read_table()


def test_three_tables_excludes_silver(parser):
    parse(
        parser,
        "".join(table(n, f"item{i}") for i, n in enumerate(TABLES))
        + table("قیمت نقره", "silver"),
    )
    assert len(parser.records) == 3
    assert {r["table_name"] for r in parser.records} == set(TABLES)


def test_quote_uses_metadata_file(parser):
    quotes = parse(parser, table(TABLES[0]))
    assert len(quotes) == 1
    q = quotes[0]
    assert q.amount == Decimal("123456")
    assert q.purity == 24
    assert (q.currency, q.unit) == ("IRR", "gram")
    assert q.retrieval_timestamp == STAMP
    assert q.source_update_timestamp is None
    assert q.source_time_raw == "۱۹:۰۰:۰۰"
    parser.read_table()
    assert len(parser.records) == 1


def test_partial_row_failure(parser):
    html = table(TABLES[0]).replace(
        "</tbody>", "<tr><th>bad</th><td>---</td><td>unknown</td></tr></tbody>"
    )
    assert len(parse(parser, html)) == 1
    assert any(e["reason"] == "invalid_row" for e in parser.errors)


@pytest.mark.parametrize("price", ["---", "0", "-1", "NaN", "Infinity"])
def test_invalid_prices(parser, price):
    assert parse(parser, table(TABLES[0], price=price)) == []
    assert any(e["reason"] == "invalid_row" for e in parser.errors)


def test_missing_metadata(parser):
    assert parse(parser, table(TABLES[0], instrument="unknown")) == []
    assert len(parser.records) == 1
    assert any(
        e["reason"] == "missing_unit_currency_or_retrieval_provenance"
        for e in parser.errors
    )


def test_malformed_metadata(parser):
    (parser.fixture_path.parent / "geram24.json").write_text("{", encoding="utf-8")
    assert parse(parser, table(TABLES[0])) == []
    assert any(e["reason"] == "invalid_row" for e in parser.errors)


def test_missing_retrieval_provenance(parser):
    parser.retrieval_timestamp = None
    assert parse(parser, table(TABLES[0])) == []
    assert len(parser.records) == 1


def test_missing_tables(parser):
    parse(parser, "<html></html>")
    assert {e["table"] for e in parser.errors} == set(TABLES)


def test_requires_content_and_soup(parser):
    with pytest.raises(ValueError):
        parser.read_table()
    with pytest.raises(ValueError):
        parser.create_soup()


def test_live_fetch_and_fixture_provenance(parser, monkeypatch):
    response = Mock(content=table(TABLES[0]).encode())
    get = Mock(return_value=response)
    monkeypatch.setattr("project_4.tools.rate_extractor.requests.get", get)
    parser.read_html_page_content(parser.source_url, timeout=3)
    get.assert_called_once_with(parser.source_url, timeout=3)
    response.raise_for_status.assert_called_once()
    assert parser.mode == "live"
    timestamp = parser.retrieval_timestamp
    parser.read_fixture()
    assert parser.mode == "fixture"
    assert parser.retrieval_timestamp == timestamp


def test_network_failure_uses_fixture(parser, monkeypatch):
    parser.fixture_path.write_bytes(b"<html>saved</html>")
    parser.fixture_path.with_suffix(".json").write_text(
        json.dumps(
            {"source_url": parser.source_url, "retrieved_at": STAMP.isoformat()}
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "project_4.tools.rate_extractor.requests.get",
        Mock(side_effect=requests.Timeout()),
    )
    parser.read_html_page_content(parser.source_url)
    assert parser.mode == "fixture"
    assert parser.retrieval_timestamp == STAMP


@pytest.mark.parametrize("empty", [False, True])
def test_missing_or_empty_fixture(parser, empty):
    if empty:
        parser.fixture_path.write_bytes(b"")
    with pytest.raises(ValueError if empty else FileNotFoundError):
        parser.read_fixture()


def test_profile_metadata_written(parser):
    parser.source_url = "https://www.tgju.org/profile/geram24"
    parser.content = '<span class="label">واحد حجمی :</span><span class="value">گرم</span><span class="label">واحد پولی :</span><span class="value">ریال</span>'.encode()
    parser.create_soup()
    parser.get_currency_and_unit()
    metadata = json.loads(
        (parser.fixture_path.parent / "geram24.json").read_text(encoding="utf-8")
    )
    assert metadata == {"instrument": "geram24", "currency": "ریال", "unit": "گرم"}
