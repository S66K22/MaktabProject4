"""Offline regression tests for TGJU retrieval, parsing, and metadata caching."""

import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from project_4.tools import rate_extractor as extractor
from project_4.tools.abstract_base_parser_class import (FIXTURE_NAMES,
                                                        TABLES_BY_URL)
from project_4.tools.rate_extractor import TGJUHtmlParser, normalize

GOLD = "https://www.tgju.org/gold-chart"
CURRENCY = "https://www.tgju.org/currency"
PROFILE = "https://www.tgju.org/profile/"
GOLD_FILE = FIXTURE_NAMES["gold"]
CURRENCY_FILE = FIXTURE_NAMES["currency"]
STAMP = datetime(2026, 12, 13, 15, 30, tzinfo=timezone.utc)


def row(
    instrument="geram24",
    price="۱۲۳٬۴۵۶",
    label="طلای ۲۴ عیار",
    *,
    attr="data-market-row",
):
    attribute = f'{attr}="{instrument}"' if attr else ""
    return f"<tr {attribute}><th>{label}</th><td>{price}</td><td>۱۹:۰۰:۰۰</td></tr>"


def table(name="قیمت طلا", rows=None, headers="<th>قیمت زنده</th><th>زمان</th>"):
    return (
        f'<table class="data-table market-table"><thead><tr><th>{name}</th>{headers}'
        f"</tr></thead><tbody>{row() if rows is None else rows}</tbody></table>"
    )


def profile(
    unit="گرم", currency="ریال", unit_label="واحد حجمی :", currency_label="واحد پولی :"
):
    def field(label, value):
        if value is None:
            return ""
        return f'<div><span class="label"><i></i>{label}</span><span class="value">{value}</span></div>'

    return (
        "<html>" + field(unit_label, unit) + field(currency_label, currency) + "</html>"
    )


def response(body):
    return Mock(content=body.encode("utf-8") if isinstance(body, str) else body)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Never allow a test to make an actual HTTP request."""
    monkeypatch.setattr(
        extractor.requests,
        "get",
        Mock(side_effect=AssertionError("Unexpected HTTP request")),
    )


@pytest.fixture
def parser(tmp_path):
    return TGJUHtmlParser(fixture_base_path=tmp_path)


def mock_fetch(monkeypatch, pages):
    def get(url, timeout):
        assert url in pages, f"Unexpected URL: {url}"
        body = pages[url]
        if isinstance(body, Exception):
            raise body
        return response(body)

    mock = Mock(side_effect=get)
    monkeypatch.setattr(extractor.requests, "get", mock)
    return mock


def cache(parser, instrument="geram24", data=None):
    path = parser.fixture_base_path / f"{instrument}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if data is None:
        data = {"instrument": instrument, "currency": "ریال", "unit": "گرم"}
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def seed_fixture(parser, filename=GOLD_FILE, url=GOLD, body=None, metadata=None):
    path = parser.fixture_base_path / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((table() if body is None else body).encode("utf-8"))
    if metadata is None:
        metadata = {"source_url": url, "retrieved_at": STAMP.isoformat()}
    path.with_suffix(".json").write_text(json.dumps(metadata), encoding="utf-8")
    return path


def reasons(parser, reason):
    return [e for e in parser.errors if e["reason"] == reason]


def parse(parser, monkeypatch, html, url=GOLD, **pages):
    mock_fetch(monkeypatch, {url: html, **pages})
    return parser.read_table(url, GOLD_FILE if url == GOLD else CURRENCY_FILE)


# Stage 1: configuration, path handling, live data and fallback.
@pytest.mark.parametrize(
    ("value", "expected"),
    [(" ۱۲۳ ٤٥٦ ", "123 456"), ("عربي كالا", "عربی کالا"), ("a\n\t b", "a b")],
)
def test_normalize(value, expected):
    assert normalize(value) == expected


def test_initial_state(parser, tmp_path):
    assert parser.fixture_base_path == tmp_path
    assert parser.records == [] and parser.errors == []
    assert str(parser.tehran_tz) == "Asia/Tehran"


@pytest.mark.parametrize("path", [GOLD_FILE, Path(GOLD_FILE), "nested/test.html"])
def test_resolve_relative_path(parser, tmp_path, path):
    assert parser._resolve_fixture_path(path) == tmp_path / path


@pytest.mark.parametrize("path", [None, 42, []])
def test_invalid_path_type(parser, path):
    with pytest.raises(TypeError):
        parser._resolve_fixture_path(path)


def test_reject_absolute_path(parser, tmp_path):
    with pytest.raises(ValueError, match="Absolute"):
        parser._resolve_fixture_path(tmp_path / GOLD_FILE)


def test_reject_traversal(parser):
    with pytest.raises(ValueError, match="escapes"):
        parser._resolve_fixture_path("../outside.html")


@pytest.mark.parametrize(
    ("url", "filename"), [(GOLD, GOLD_FILE), (CURRENCY, CURRENCY_FILE)]
)
def test_live_roundtrip(parser, monkeypatch, url, filename):
    resp = response("<html>market</html>")
    get = Mock(return_value=resp)
    monkeypatch.setattr(extractor.requests, "get", get)
    data = parser.read_html_page_content(url, filename, timeout=3)
    get.assert_called_once_with(url, timeout=3)
    resp.raise_for_status.assert_called_once_with()
    assert data["mode"] == "live" and data["source_url"] == url
    assert data["retrieval_timestamp"].utcoffset() is not None
    assert data["retrieval_timestamp"].tzinfo == parser.tehran_tz
    assert data["fixture_path"].read_bytes() == data["content"]
    saved = parser.read_fixture(filename)
    assert saved["mode"] == "fixture"
    for key in ("content", "source_url", "retrieval_timestamp", "fixture_path"):
        assert saved[key] == data[key]


@pytest.mark.parametrize(
    "error", [requests.Timeout(), requests.ConnectionError(), requests.HTTPError()]
)
@pytest.mark.parametrize(
    ("url", "filename"), [(GOLD, GOLD_FILE), (CURRENCY, CURRENCY_FILE)]
)
def test_network_fallback(parser, monkeypatch, error, url, filename):
    path = seed_fixture(parser, filename, url)
    if isinstance(error, requests.HTTPError):
        resp = response("bad status")
        resp.raise_for_status.side_effect = error
        monkeypatch.setattr(extractor.requests, "get", Mock(return_value=resp))
    else:
        mock_fetch(monkeypatch, {url: error})
    data = parser.read_html_page_content(url, filename)
    assert data["mode"] == "fixture" and data["retrieval_timestamp"] == STAMP
    assert data["source_url"] == url and data["content"] == path.read_bytes()


def test_missing_fallback(parser, monkeypatch):
    mock_fetch(monkeypatch, {GOLD: requests.Timeout()})
    with pytest.raises(ValueError, match="No fixture") as info:
        parser.read_html_page_content(GOLD, GOLD_FILE)
    assert isinstance(info.value.__cause__, requests.Timeout)


@pytest.mark.parametrize(
    ("url", "filename"),
    [
        (GOLD, CURRENCY_FILE),
        (CURRENCY, GOLD_FILE),
        (PROFILE + "geram24", GOLD_FILE),
        (GOLD, "custom.html"),
    ],
)
def test_reject_wrong_market_association(parser, url, filename):
    with pytest.raises(ValueError, match="do not match"):
        parser.read_html_page_content(url, filename)
    extractor.requests.get.assert_not_called()


def test_empty_response(parser, monkeypatch):
    mock_fetch(monkeypatch, {GOLD: b" \n"})
    with pytest.raises(ValueError, match="Empty response"):
        parser.read_html_page_content(GOLD, GOLD_FILE)


def test_market_save_failure(parser, monkeypatch, caplog):
    mock_fetch(monkeypatch, {GOLD: "<html>ok</html>"})
    monkeypatch.setattr(Path, "write_bytes", Mock(side_effect=OSError("disk full")))
    assert parser.read_html_page_content(GOLD, GOLD_FILE)["mode"] == "live"
    assert "fixture save failed" in caplog.text


def test_missing_fixture_direct(parser):
    with pytest.raises(FileNotFoundError):
        parser.read_fixture(GOLD_FILE)


def test_empty_fixture(parser):
    seed_fixture(parser, body="  ")
    with pytest.raises(ValueError, match="Empty fixture"):
        parser.read_fixture(GOLD_FILE)


def test_missing_provenance(parser):
    seed_fixture(parser).with_suffix(".json").unlink()
    with pytest.raises(ValueError, match="provenance"):
        parser.read_fixture(GOLD_FILE)


@pytest.mark.parametrize(
    "metadata",
    [
        [],
        123,
        {},
        {"retrieved_at": None},
        {"retrieved_at": 123},
        {"retrieved_at": ""},
        {"retrieved_at": "invalid"},
        {"retrieved_at": "2026-12-13T19:00:00"},
        {"retrieved_at": STAMP.isoformat()},
        {"retrieved_at": STAMP.isoformat(), "source_url": ""},
        {"retrieved_at": STAMP.isoformat(), "source_url": CURRENCY},
    ],
)
def test_bad_provenance(parser, metadata):
    seed_fixture(parser, metadata=metadata)
    with pytest.raises(ValueError):
        parser.read_fixture(GOLD_FILE)


def test_malformed_provenance(parser):
    seed_fixture(parser).with_suffix(".json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        parser.read_fixture(GOLD_FILE)


def test_wrong_source_fallback(parser, monkeypatch):
    seed_fixture(parser, url=CURRENCY)
    mock_fetch(monkeypatch, {GOLD: requests.Timeout()})
    with pytest.raises(ValueError, match="source URL"):
        parser.read_html_page_content(GOLD, GOLD_FILE)


def test_unreadable_fallback(parser, monkeypatch):
    seed_fixture(parser)
    mock_fetch(monkeypatch, {GOLD: requests.Timeout()})
    monkeypatch.setattr(parser, "read_fixture", Mock(side_effect=OSError("unreadable")))
    with pytest.raises(ValueError, match="Cannot read fixture"):
        parser.read_html_page_content(GOLD, GOLD_FILE)


# Stage 2: market table selection, price parsing, cache and isolation.
@pytest.mark.parametrize("url", [GOLD, CURRENCY])
def test_market_specific_tables(parser, monkeypatch, url):
    names = TABLES_BY_URL[url]
    html = ""
    for i, name in enumerate(names):
        instrument = f"item{i}"
        cache(parser, instrument)
        html += table(
            name, row(instrument, label="دلار" if url == CURRENCY else "طلای ۲۴ عیار")
        )
    html += table("قیمت نقره", row("silver"))
    html += table("عنوان" if url == GOLD else "قیمت طلا", row("other"))
    quotes = parse(parser, monkeypatch, html, url)
    assert len(quotes) == len(names)
    assert {q.table_name for q in quotes} == set(names)
    assert {q.asset for q in quotes} == ({"gold"} if url == GOLD else {"currency"})
    assert parser.errors == []


def test_missing_tables_and_invalid_headers(parser, monkeypatch):
    html = (
        table(headers="<th>زمان</th>")
        + '<table class="data-table market-table"></table>'
    )
    assert parse(parser, monkeypatch, html) == []
    assert len(reasons(parser, "invalid_headers")) == 1
    assert {e["table"] for e in reasons(parser, "missing_table")} == set(
        TABLES_BY_URL[GOLD][1:]
    )


def test_unsupported_market_resets_state(parser):
    parser.records = ["old"]
    parser.errors = ["old"]
    with pytest.raises(ValueError, match="Unsupported market"):
        parser.read_table(PROFILE + "geram24", "geram24.html")
    assert parser.records == parser.errors == []
    extractor.requests.get.assert_not_called()


def test_failed_retrieval_resets_state(parser, monkeypatch):
    parser.records = ["old"]
    parser.errors = ["old"]
    mock_fetch(monkeypatch, {GOLD: requests.Timeout()})
    with pytest.raises(ValueError):
        parser.read_table(GOLD, GOLD_FILE)
    assert parser.records == parser.errors == []


@pytest.mark.parametrize(
    ("label", "purity", "fineness"),
    [
        ("طلای ۲۴ عیار", 24, None),
        ("طلای ۱۸ عیار / ۷۴۰", 18, 740),
        ("طلای ۱۸ عیار / ۷۵۰", 18, 750),
        ("مظنه", None, None),
    ],
)
def test_quote_properties(parser, monkeypatch, label, purity, fineness):
    cache(parser)
    (q,) = parse(parser, monkeypatch, table(rows=row(price="۱۲۳٬۴۵۶٫۷۵", label=label)))
    assert q.amount == Decimal("123456.75")
    assert (q.purity, q.fineness) == (purity, fineness)
    assert (q.currency, q.unit) == ("ریال", "گرم")
    assert q.instrument_id == "geram24" and q.source_time_raw == "۱۹:۰۰:۰۰"
    assert (
        str(q.source_url) == GOLD and q.mode == "live" and q.parse_status == "success"
    )
    assert q.source_update_timestamp is None


@pytest.mark.parametrize(
    "price", ["---", "0", "-1", "NaN", "Infinity", "-Infinity", ""]
)
def test_invalid_prices(parser, monkeypatch, price):
    assert parse(parser, monkeypatch, table(rows=row(price=price))) == []
    assert len(reasons(parser, "invalid_row")) == 1
    assert parser.records == []


def test_incomplete_and_duplicate_rows(parser, monkeypatch):
    cache(parser)
    html = table(
        rows="<tr><th>bad</th></tr><tr></tr>" + row(price="---") + row() + row()
    )
    quotes = parse(parser, monkeypatch, html)
    assert len(quotes) == 1 and len(parser.records) == 1
    assert len(reasons(parser, "invalid_row")) == 4
    assert "Duplicate instrument" in reasons(parser, "invalid_row")[-1]["detail"]


def test_reordered_headers_and_slug(parser, monkeypatch):
    cache(parser)
    html = table(
        headers="<th>زمان</th><th>قیمت زنده</th>",
        rows='<tr data-market-nameslug="geram24"><th>طلای ۲۴ عیار</th><td>۱۹:۰۰:۰۰</td><td>1,234</td></tr>',
    )
    (q,) = parse(parser, monkeypatch, html)
    assert q.amount == Decimal("1234") and q.instrument_id == "geram24"


def test_label_fallback_ascii(parser, monkeypatch):
    cache(parser, "geram24")
    (q,) = parse(parser, monkeypatch, table(rows=row(label="geram24", attr=None)))
    assert q.instrument_id == "geram24"


@pytest.mark.parametrize(
    "instrument", ["../evil", "a/b", "a.b", "طلا", "gold-chart", "CURRENCY", "", None]
)
def test_invalid_instrument_cache_path(parser, instrument):
    with pytest.raises(ValueError):
        parser._instrument_metadata_path(instrument)


def test_cache_legacy_and_whitespace(parser):
    cache(parser, data={"unit": " گرم ", "currency": " ریال "})
    assert parser._get_instrument_metadata("geram24", 3) == {
        "instrument": "geram24",
        "unit": "گرم",
        "currency": "ریال",
    }
    extractor.requests.get.assert_not_called()


@pytest.mark.parametrize(
    "bad",
    [
        "{",
        "[]",
        "null",
        "{}",
        '{"currency": "ریال", "unit": null}',
        '{"currency": 42, "unit": "گرم"}',
        '{"currency": "ریال", "unit": " "}',
        '{"instrument": "other", "currency": "ریال", "unit": "گرم"}',
    ],
)
def test_bad_cache_refresh(parser, monkeypatch, bad):
    path = cache(parser)
    path.write_text(bad, encoding="utf-8")
    get = mock_fetch(monkeypatch, {PROFILE + "geram24": profile()})
    data = parser._get_instrument_metadata("geram24", 4)
    get.assert_called_once_with(PROFILE + "geram24", timeout=4)
    assert data == json.loads(path.read_text(encoding="utf-8"))
    assert data["unit"] == "گرم"


def test_cache_miss_then_hit_preserves_market_data(parser, monkeypatch):
    cache(parser, "geram24")
    html = table(rows=row("new_gold") + row())
    get = mock_fetch(monkeypatch, {GOLD: html, PROFILE + "new_gold": profile()})
    quotes = parser.read_table(GOLD, GOLD_FILE, timeout=4)
    assert len(quotes) == 2
    assert all(str(q.source_url) == GOLD and q.mode == "live" for q in quotes)
    assert quotes[0].retrieval_timestamp == quotes[1].retrieval_timestamp
    assert (parser.fixture_base_path / GOLD_FILE).read_text(encoding="utf-8") == html
    sidecar = json.loads(
        (parser.fixture_base_path / GOLD_FILE)
        .with_suffix(".json")
        .read_text(encoding="utf-8")
    )
    assert (
        datetime.fromisoformat(sidecar["retrieved_at"]) == quotes[0].retrieval_timestamp
    )
    assert not (parser.fixture_base_path / "new_gold.html").exists()
    assert len(parser.read_table(GOLD, GOLD_FILE, timeout=4)) == 2
    assert [(c.args[0], c.kwargs["timeout"]) for c in get.call_args_list] == [
        (GOLD, 4),
        (PROFILE + "new_gold", 4),
        (GOLD, 4),
    ]


def test_nested_market_uses_same_cache(parser, monkeypatch):
    get = mock_fetch(monkeypatch, {GOLD: table(), PROFILE + "geram24": profile()})
    nested = Path("nested") / GOLD_FILE
    assert len(parser.read_table(GOLD, nested)) == 1
    assert (parser.fixture_base_path / "geram24.json").is_file()
    assert not (parser.fixture_base_path / "nested" / "geram24.json").exists()
    assert len(parser.read_table(GOLD, nested)) == 1
    assert get.call_count == 3


def test_profile_failure_isolated(parser, monkeypatch):
    cache(parser)
    html = table(rows=row("bad") + row())
    mock_fetch(monkeypatch, {GOLD: html, PROFILE + "bad": requests.Timeout()})
    (q,) = parser.read_table(GOLD, GOLD_FILE)
    assert q.instrument_id == "geram24"
    assert len(parser.records) == 2
    assert reasons(parser, "metadata_error")[0]["instrument_id"] == "bad"
    assert not (parser.fixture_base_path / "bad.json").exists()


def test_failed_enrichment_does_not_block_duplicate(parser, monkeypatch):
    attempts = iter([requests.Timeout(), profile()])

    def get(url, timeout):
        if url == GOLD:
            return response(table(rows=row() + row()))
        assert url == PROFILE + "geram24"
        item = next(attempts)
        if isinstance(item, Exception):
            raise item
        return response(item)

    monkeypatch.setattr(extractor.requests, "get", get)
    assert len(parser.read_table(GOLD, GOLD_FILE)) == 1
    assert len(reasons(parser, "metadata_error")) == 1
    assert len(parser.records) == 2


def test_fixture_quotes_preserve_provenance(parser, monkeypatch):
    seed_fixture(parser)
    cache(parser)
    mock_fetch(monkeypatch, {GOLD: requests.Timeout()})
    (q,) = parser.read_table(GOLD, GOLD_FILE)
    assert (
        q.mode == "fixture"
        and str(q.source_url) == GOLD
        and q.retrieval_timestamp == STAMP
    )


@pytest.mark.parametrize("missing", ["source_url", "retrieval_timestamp"])
def test_defensive_missing_provenance(parser, monkeypatch, missing):
    data = {
        "content": table().encode(),
        "source_url": GOLD,
        "retrieval_timestamp": STAMP,
    }
    data[missing] = None
    monkeypatch.setattr(parser, "read_html_page_content", Mock(return_value=data))
    assert parser.read_table(GOLD, GOLD_FILE) == []
    assert len(reasons(parser, "missing_unit_currency_or_retrieval_provenance")) == 1


def test_defensive_empty_table_content(parser, monkeypatch):
    monkeypatch.setattr(
        parser, "read_html_page_content", Mock(return_value={"content": b""})
    )
    with pytest.raises(ValueError, match="Load nonempty"):
        parser.read_table(GOLD, GOLD_FILE)


# Stage 3: Persian profile parsing and successful-only persistence.
@pytest.mark.parametrize(
    ("unit_label", "currency_label"),
    [
        ("واحد حجمی:", "واحد پولی:"),
        ("واحد حجمي  :", "واحد پولي :"),
        ("واحد\u200cحجمی：", "واحد\u200f پولی :"),
        ("واحد حجمی", "واحد پولی"),
        ("واحد\n حجمی :", "واحد\t پولی:"),
    ],
)
def test_profile_normalized_labels(parser, monkeypatch, unit_label, currency_label):
    url = PROFILE + "geram24/"
    get = mock_fetch(
        monkeypatch, {url: profile("«گرم»", '"ریال"', unit_label, currency_label)}
    )
    result = parser.get_currency_and_unit(url, "geram24.html", timeout=6)
    assert result == {"instrument": "geram24", "unit": "گرم", "currency": "ریال"}
    get.assert_called_once_with(url, timeout=6)
    assert (
        json.loads(
            (parser.fixture_base_path / "geram24.json").read_text(encoding="utf-8")
        )
        == result
    )
    assert not (parser.fixture_base_path / "geram24.html").exists()


@pytest.mark.parametrize(
    ("unit", "currency"),
    [
        (None, "ریال"),
        ("گرم", None),
        (None, None),
        (" ", "ریال"),
        ('""', "ریال"),
        ("گرم", "«»"),
    ],
)
def test_incomplete_profile_not_cached(parser, monkeypatch, unit, currency):
    url = PROFILE + "geram24"
    mock_fetch(monkeypatch, {url: profile(unit, currency)})
    with pytest.raises(ValueError, match="nonempty string"):
        parser.get_currency_and_unit(url, "geram24.html")
    assert not (parser.fixture_base_path / "geram24.json").exists()


def test_profile_missing_value_does_not_borrow(parser, monkeypatch):
    url = PROFILE + "geram24"
    html = '<div><span class="label">واحد حجمی:</span><span class="label">واحد پولی:</span><span class="value">ریال</span></div>'
    mock_fetch(monkeypatch, {url: html})
    with pytest.raises(ValueError, match="unit"):
        parser.get_currency_and_unit(url, "geram24.html")


def test_profile_exact_label_and_first_valid_value(parser, monkeypatch):
    url = PROFILE + "geram24"
    # Use one HTML document; concatenated <html> roots are parser-dependent.
    sections = (
        profile("wrong", "wrong", "توضیح واحد حجمی:", "توضیح واحد پولی:"),
        profile("", "ریال"),
        profile("گرم", "دلار"),
    )
    html = (
        "<html><body>"
        + "".join(
            section.removeprefix("<html>").removesuffix("</html>")
            for section in sections
        )
        + "</body></html>"
    )
    mock_fetch(monkeypatch, {url: html})
    result = parser.get_currency_and_unit(url, "geram24.html")
    assert (result["unit"], result["currency"]) == ("گرم", "ریال")


def test_profile_wrong_sibling_type(parser, monkeypatch):
    url = PROFILE + "geram24"
    html = (
        '<span class="label">واحد حجمی:</span><div class="value">wrong</div>'
        + profile("گرم", "ریال")
    )
    mock_fetch(monkeypatch, {url: html})
    assert parser.get_currency_and_unit(url, "geram24.html")["unit"] == "گرم"


@pytest.mark.parametrize(
    "url",
    [
        GOLD,
        "http://www.tgju.org/profile/geram24",
        "https://other.example/profile/geram24",
        PROFILE,
        PROFILE + "../geram24",
        PROFILE + "currency",
    ],
)
def test_profile_invalid_url_or_reserved_id(parser, url):
    with pytest.raises(ValueError):
        parser.get_currency_and_unit(url, "geram24.html")
    extractor.requests.get.assert_not_called()


def test_profile_no_fallback_even_if_html_exists(parser, monkeypatch):
    url = PROFILE + "geram24"
    seed_fixture(parser, "geram24.html", url, profile())
    mock_fetch(monkeypatch, {url: requests.Timeout()})
    with pytest.raises(ValueError, match="Live profile retrieval failed"):
        parser.get_currency_and_unit(url, "geram24.html")


def test_profile_creates_cache_directory(tmp_path, monkeypatch):
    parser = TGJUHtmlParser(tmp_path / "new" / "fixtures")
    url = PROFILE + "geram24"
    mock_fetch(monkeypatch, {url: profile()})
    parser.get_currency_and_unit(url, "geram24.html")
    assert (parser.fixture_base_path / "geram24.json").is_file()


def test_profile_cache_save_failure_returns_valid_metadata(parser, monkeypatch, caplog):
    url = PROFILE + "geram24"
    mock_fetch(monkeypatch, {url: profile()})
    monkeypatch.setattr(Path, "write_text", Mock(side_effect=OSError("disk full")))
    assert parser.get_currency_and_unit(url, "geram24.html")["unit"] == "گرم"
    assert "cache save failed" in caplog.text


def test_profile_defensive_empty_content(parser, monkeypatch):
    monkeypatch.setattr(
        parser, "read_html_page_content", Mock(return_value={"content": b""})
    )
    with pytest.raises(ValueError, match="Load nonempty"):
        parser.get_currency_and_unit(PROFILE + "geram24", "geram24.html")


def test_incomplete_metadata_retry(parser, monkeypatch):
    url = PROFILE + "geram24"
    mock_fetch(monkeypatch, {url: profile(unit=None)})
    with pytest.raises(ValueError):
        parser._get_instrument_metadata("geram24", 3)
    assert not (parser.fixture_base_path / "geram24.json").exists()
    mock_fetch(monkeypatch, {url: profile()})
    assert parser._get_instrument_metadata("geram24", 3)["unit"] == "گرم"


# Run the tests:
# pytest tests/test_rate_extractor.py -v

# Run with statement and branch coverage:
# pytest tests/test_rate_extractor.py --cov=project_4.tools.rate_extractor --cov-branch --cov-report=term-missing

# To generate an interactive HTML coverage report:
# pytest tests/test_rate_extractor.py --cov=project_4.tools.rate_extractor --cov-branch --cov-report=html
