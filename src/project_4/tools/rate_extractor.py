"""TGJU table parsing with partial-row diagnostics and explicit provenance."""

import json
import logging
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

from project_4.domain.quote_result import QuoteResult

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

FIXTURE_NAMES = {"gold": "gold-chart.html", "currency": "currency.html"}
FIXTURE_SOURCES = {
    FIXTURE_NAMES["gold"]: "https://www.tgju.org/gold-chart",
    FIXTURE_NAMES["currency"]: "https://www.tgju.org/currency",
}


TABLES_BY_URL = {
    FIXTURE_SOURCES[FIXTURE_NAMES["gold"]]: (
        "قیمت طلا",
        "مظنه / مثقال طلا",
        "قیمت آبشده",
    ),
    FIXTURE_SOURCES[FIXTURE_NAMES["currency"]]: ("عنوان",),
}
# Keep the aggregate for compatibility; parsing uses TABLES_BY_URL.
TABLES = tuple(name for names in TABLES_BY_URL.values() for name in names)


def normalize(text):
    return " ".join(text.translate(DIGITS).replace("ي", "ی").replace("ك", "ک").split())


class HtmlParse:
    def __init__(self, fixture_base_path="src/data/fixtures"):
        self.tehran_tz = ZoneInfo("Asia/Tehran")
        self.records = []
        self.errors = []
        self.fixture_base_path = Path(fixture_base_path)

    def _resolve_fixture_path(self, fixture_path: str | Path) -> Path:
        if isinstance(fixture_path, str):
            fixture_path = Path(fixture_path)
        elif not isinstance(fixture_path, Path):
            raise TypeError("Invalid fixture path type")

        if fixture_path.is_absolute():
            raise ValueError("Absolute fixture paths are not allowed")

        base_path = self.fixture_base_path.resolve()
        resolved_path = (base_path / fixture_path).resolve()

        if not resolved_path.is_relative_to(base_path):
            raise ValueError("Fixture path escapes the fixture directory")

        return resolved_path

    def read_html_page_content(self, url, fixture_path, timeout=15):
        resolved_path = self._resolve_fixture_path(fixture_path)
        expected_url = FIXTURE_SOURCES.get(resolved_path.name)
        is_market_request = url in FIXTURE_SOURCES.values()

        # A reserved market fixture must only be used with its own URL.
        if (expected_url is not None or is_market_request) and expected_url != url:
            raise ValueError("Market URL and fixture filename do not match")

        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            if not is_market_request:
                raise ValueError(f"Live profile retrieval failed: {url}") from exc

            logging.warning("Live load failed; trying fixture: %s", exc)
            if not resolved_path.is_file():
                raise ValueError(f"No fixture found: {resolved_path}") from exc

            # Pass the original relative path, not the resolved absolute path.
            try:
                data = self.read_fixture(fixture_path)
            except OSError as fixture_exc:
                raise ValueError(
                    f"Cannot read fixture: {resolved_path}"
                ) from fixture_exc

            if data["source_url"] != url:
                raise ValueError("Fixture source URL does not match requested URL")
            return data

        if not response.content.strip():
            raise ValueError("Empty response")
        content = response.content
        retrieval_timestamp = datetime.now(self.tehran_tz)

        if is_market_request:
            try:
                resolved_path.parent.mkdir(parents=True, exist_ok=True)
                resolved_path.write_bytes(content)
                resolved_path.with_suffix(".json").write_text(
                    json.dumps(
                        {
                            "source_url": url,
                            "retrieved_at": retrieval_timestamp.isoformat(),
                        }
                    ),
                    encoding="utf-8",
                )
            except OSError as exc:
                logging.warning("Loaded live data; fixture save failed: %s", exc)

        return {
            "content": content,
            "mode": "live",
            "source_url": url,
            "metadata": {},
            "retrieval_timestamp": retrieval_timestamp,
            "fixture_path": resolved_path,
        }

    def read_fixture(self, fixture_path: str | Path):
        fixture_path = self._resolve_fixture_path(fixture_path)
        content = fixture_path.read_bytes()
        if not content.strip():
            raise ValueError("Empty fixture")

        metadata_path = fixture_path.with_suffix(".json")
        if not metadata_path.is_file():
            raise ValueError("Fixture provenance file is missing")

        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(metadata, dict):
            raise ValueError("Fixture metadata must be a JSON object")

        retrieved_at = metadata.get("retrieved_at")
        if not isinstance(retrieved_at, str) or not retrieved_at.strip():
            raise ValueError("Fixture retrieved_at must be a nonempty string")

        retrieval_timestamp = datetime.fromisoformat(retrieved_at)
        if retrieval_timestamp.utcoffset() is None:
            raise ValueError("Fixture timestamp needs timezone")

        source_url = metadata.get("source_url")
        if not isinstance(source_url, str) or not source_url.strip():
            raise ValueError("Fixture source_url must be a nonempty string")

        expected_url = FIXTURE_SOURCES.get(fixture_path.name)
        if expected_url is not None and source_url != expected_url:
            raise ValueError("Fixture source URL does not match fixture filename")

        return {
            "content": content,
            "mode": "fixture",
            "source_url": source_url,
            "metadata": metadata,
            "retrieval_timestamp": retrieval_timestamp,
            "fixture_path": fixture_path,
        }

    def _instrument_metadata_path(self, instrument: str) -> Path:
        """Use one cache directory and reject unsafe or reserved identifiers."""
        if not isinstance(instrument, str) or not re.fullmatch(
            r"[A-Za-z0-9_-]+", instrument
        ):
            raise ValueError("Invalid instrument identifier for metadata lookup")
        if instrument.lower() in {
            Path(name).stem.lower() for name in FIXTURE_NAMES.values()
        }:
            raise ValueError("Instrument identifier conflicts with market fixture")
        return self._resolve_fixture_path(f"{instrument}.json")

    @staticmethod
    def _validate_instrument_metadata(metadata, instrument: str) -> dict:
        """Validate cached or freshly extracted currency and unit."""
        if not isinstance(metadata, dict):
            raise ValueError("Instrument metadata must be a JSON object")
        if "instrument" in metadata and metadata["instrument"] != instrument:
            raise ValueError("Metadata instrument does not match requested instrument")
        for field in ("currency", "unit"):
            value = metadata.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"Instrument metadata {field} must be a nonempty string"
                )
        return {
            **metadata,
            "instrument": instrument,
            "currency": metadata["currency"].strip(),
            "unit": metadata["unit"].strip(),
        }

    def _get_instrument_metadata(self, instrument: str, timeout: int) -> dict:
        """Read a valid cache entry, or refresh it from the profile page."""
        json_path = self._instrument_metadata_path(instrument)
        try:
            metadata = json.loads(json_path.read_text(encoding="utf-8"))
            return self._validate_instrument_metadata(metadata, instrument)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as exc:
            logging.warning(
                "Invalid metadata cache for %s; refreshing: %s", instrument, exc
            )

        metadata = self.get_currency_and_unit(
            url=f"https://www.tgju.org/profile/{instrument}",
            fixture_path=f"{instrument}.html",
            timeout=timeout,
        )
        return self._validate_instrument_metadata(metadata, instrument)

    def read_table(self, url: str, fixture_path: str | Path, timeout: int = 15):
        # Diagnostics belong to this attempt, even if retrieval fails.
        self.records, self.errors = [], []
        if url not in TABLES_BY_URL:
            raise ValueError(f"Unsupported market URL: {url}")
        expected_tables = TABLES_BY_URL[url]

        data = self.read_html_page_content(url, fixture_path, timeout)
        if not data["content"].strip():
            raise ValueError("Load nonempty content first")
        soup = BeautifulSoup(data["content"], "lxml")

        quotes, found, seen = [], set(), set()
        for table in soup.select("table.data-table.market-table"):
            heading = table.find("th")
            name = normalize(heading.get_text(" ", strip=True)) if heading else ""
            if name not in expected_tables:
                continue
            found.add(name)
            headers = [
                normalize(h.get_text(" ", strip=True)) for h in table.select("thead th")
            ]
            if "قیمت زنده" not in headers or "زمان" not in headers:
                self.errors.append({"table": name, "reason": "invalid_headers"})
                continue
            price_index = headers.index("قیمت زنده")
            time_index = headers.index("زمان")
            for row in table.select("tbody tr"):
                values = [
                    c.get_text(" ", strip=True)
                    for c in row.find_all(["th", "td"], recursive=False)
                ]
                label = normalize(values[0]) if values else ""
                instrument = (
                    row.get("data-market-row")
                    or row.get("data-market-nameslug")
                    or label
                )
                try:
                    if len(values) <= max(price_index, time_index) or not label:
                        raise ValueError("Incomplete row")
                    if instrument in seen:
                        raise ValueError("Duplicate instrument")
                    amount = Decimal(
                        normalize(values[price_index])
                        .replace(",", "")
                        .replace("٬", "")
                        .replace("٫", ".")
                    )
                    if not amount.is_finite() or amount <= 0:
                        raise ValueError("Price must be finite and positive")
                    record = dict(
                        instrument_id=instrument,
                        source_label=label,
                        table_name=name,
                        amount=amount,
                        source_time_raw=values[time_index],
                    )
                    # Keep price-level records even when enrichment fails.
                    self.records.append(record)
                    if data["retrieval_timestamp"] is None or not data["source_url"]:
                        self.errors.append(
                            {
                                "instrument_id": instrument,
                                "table": name,
                                "reason": "missing_unit_currency_or_retrieval_provenance",
                            }
                        )
                        continue
                    try:
                        metadata = self._get_instrument_metadata(instrument, timeout)
                    except (OSError, ValueError, requests.RequestException) as exc:
                        self.errors.append(
                            {
                                "table": name,
                                "instrument_id": instrument,
                                "reason": "metadata_error",
                                "detail": str(exc),
                            }
                        )
                        continue
                    purity = (
                        24
                        if label == "طلای 24 عیار"
                        else 18
                        if "18 عیار" in label
                        else None
                    )
                    fineness = (
                        740 if "/ 740" in label else 750 if "/ 750" in label else None
                    )
                    quote = QuoteResult(
                        **record,
                        asset="currency" if name == "عنوان" else "gold",
                        purity=purity,
                        fineness=fineness,
                        currency=metadata["currency"],
                        unit=metadata["unit"],
                        market="Iran",
                        source_url=data["source_url"],
                        retrieval_timestamp=data["retrieval_timestamp"],
                        source_update_timestamp=None,
                        mode=data["mode"],
                        parse_status="success",
                    )
                    quotes.append(quote)
                    # A failed row must not block a later valid duplicate.
                    seen.add(instrument)
                except (ValueError, InvalidOperation) as exc:
                    self.errors.append(
                        {
                            "table": name,
                            "instrument_id": instrument,
                            "reason": "invalid_row",
                            "detail": str(exc),
                        }
                    )
        for name in expected_tables:
            if name not in found:
                self.errors.append({"table": name, "reason": "missing_table"})
        return quotes

    def get_currency_and_unit(
        self, url: str, fixture_path: str | Path, timeout: int = 15
    ) -> dict:
        """Extract and cache complete metadata from a TGJU instrument profile."""
        parsed = urlparse(url)
        match = re.fullmatch(r"/profile/([A-Za-z0-9_-]+)/?", parsed.path)
        if parsed.scheme != "https" or parsed.netloc != "www.tgju.org" or not match:
            raise ValueError("Invalid TGJU profile URL")
        instrument = match.group(1)
        json_path = self._instrument_metadata_path(instrument)

        data = self.read_html_page_content(url, fixture_path, timeout)
        if not data["content"].strip():
            raise ValueError("Load nonempty content first")
        soup = BeautifulSoup(data["content"], "lxml")
        fields = {"واحد حجمی": "unit", "واحد پولی": "currency"}
        metadata = {"instrument": instrument, "currency": None, "unit": None}
        for label in soup.select("span.label"):
            # Ignore bidi marks and normalize Persian/Arabic letter variants.
            text = label.get_text(" ", strip=True)
            text = re.sub(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", text)
            text = normalize(text.replace("\u200c", " ").replace("\u200d", ""))
            field = fields.get(text.rstrip(":： "))
            if field is None or metadata[field]:
                continue

            # Do not borrow the value belonging to a later label.
            value = label.find_next_sibling()
            if (
                value is None
                or value.name != "span"
                or "value" not in value.get("class", [])
            ):
                continue
            cleaned = " ".join(value.get_text(" ", strip=True).split())
            cleaned = cleaned.strip("\"'«»“”‘’ ").strip()
            if cleaned:
                metadata[field] = cleaned
            if metadata["unit"] and metadata["currency"]:
                break

        metadata = self._validate_instrument_metadata(metadata, instrument)
        try:
            json_path.parent.mkdir(parents=True, exist_ok=True)
            json_path.write_text(
                json.dumps(metadata, ensure_ascii=False, indent=4), encoding="utf-8"
            )
        except OSError as exc:
            logging.warning("Loaded profile metadata; cache save failed: %s", exc)
        return metadata


if __name__ == "__main__":
    parser = HtmlParse()
    tables = parser.read_table(
        "https://www.tgju.org/currency", FIXTURE_NAMES["currency"]
    )
    print(tables)
