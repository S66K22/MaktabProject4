"""TGJU table parsing with partial-row diagnostics and explicit provenance."""

import json
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

from project_4.domain.quote_result import QuoteResult

TABLES = ("قیمت طلا", "مظنه / مثقال طلا", "قیمت آبشده", "عنوان")
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize(text):
    return " ".join(text.translate(DIGITS).replace("ي", "ی").replace("ك", "ک").split())


class HtmlParse:
    def __init__(
        self,
        fixture_path="src/data/fixtures/gold_prices.html",
        instrument_metadata=None,
    ):
        self.fixture_path = Path(fixture_path)
        self.content = b""
        self.tehran_tz = ZoneInfo("Asia/Tehran")
        self.mode = "fixture"
        self.source_url = "https://www.tgju.org/gold-chart"
        self.retrieval_timestamp = None
        self.instrument_metadata = instrument_metadata or {}
        self.records = []
        self.errors = []

    def read_html_page_content(self, url, timeout=15):
        self.content, self.retrieval_timestamp = b"", None
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
        except requests.RequestException as exc:
            logging.warning("Live load failed; trying fixture: %s", exc)
            self.read_fixture()
            return
        if not response.content.strip():
            raise ValueError("Empty response")
        self.content = response.content
        self.mode, self.source_url = "live", url
        self.retrieval_timestamp = datetime.now(self.tehran_tz)
        try:
            self.fixture_path.parent.mkdir(parents=True, exist_ok=True)
            self.fixture_path.write_bytes(self.content)
            self.fixture_path.with_suffix(".json").write_text(
                json.dumps(
                    {
                        "source_url": url,
                        "retrieved_at": self.retrieval_timestamp.isoformat(),
                    }
                ),
                encoding="utf-8",
            )
        except OSError as exc:
            logging.warning("Loaded live data; fixture save failed: %s", exc)

    def read_fixture(self):
        self.content, self.retrieval_timestamp = b"", None
        content = self.fixture_path.read_bytes()
        if not content.strip():
            raise ValueError("Empty fixture")
        self.mode = "fixture"
        metadata_path = self.fixture_path.with_suffix(".json")
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            timestamp = datetime.fromisoformat(metadata["retrieved_at"])
            if timestamp.utcoffset() is None:
                raise ValueError("Fixture timestamp needs timezone")
            self.retrieval_timestamp = timestamp
            self.source_url = metadata["source_url"]
        self.content = content

    def read_table(self, url: str, timeout: int = 15):
        self.read_html_page_content(url, timeout)
        if not self.content.strip():
            raise ValueError("Load nonempty content first")
        soup = BeautifulSoup(self.content, "lxml")

        self.records, self.errors = [], []
        quotes, found, seen = [], set(), set()
        for table in soup.select("table.data-table.market-table"):
            heading = table.find("th")
            name = normalize(heading.get_text(" ", strip=True)) if heading else ""
            if name not in TABLES:
                continue
            found.add(name)
            headers = [
                normalize(h.get_text(" ", strip=True)) for h in table.select("thead th")
            ]
            if "قیمت زنده" not in headers or "زمان" not in headers:
                self.errors.append({"table": name, "reason": "invalid_headers"})
                continue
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
                    price_index, time_index = headers.index("قیمت زنده"), headers.index(
                        "زمان"
                    )
                    if len(values) <= max(price_index, time_index) or not label:
                        raise ValueError("Incomplete row")
                    if instrument in seen:
                        raise ValueError("Duplicate instrument")
                    seen.add(instrument)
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
                    self.records.append(record)
                    metadata = {}
                    json_path = self.fixture_path.parent / f"{instrument}.json"
                    if not json_path.exists():
                        metadata = self.get_currency_and_unit(
                            url=f"https://www.tgju.org/profile/{instrument}"
                        )
                    else:
                        with open(
                            f"{self.fixture_path.parent}/{instrument}.json",
                            "r",
                            encoding="utf-8",
                        ) as file:
                            metadata = json.load(file)
                    if (
                        not metadata.get("unit")
                        or not metadata.get("currency")
                        or self.retrieval_timestamp is None
                    ):
                        self.errors.append(
                            {
                                "instrument_id": instrument,
                                "table": name,
                                "reason": "missing_unit_currency_or_retrieval_provenance",
                            }
                        )
                        continue
                    purity = (
                        24
                        if label == "طلای 24 عیار"
                        else 18 if "18 عیار" in label else None
                    )
                    fineness = (
                        740 if "/ 740" in label else 750 if "/ 750" in label else None
                    )
                    quotes.append(
                        QuoteResult(
                            **record,
                            asset="currency" if name == "عنوان" else "gold",
                            purity=purity,
                            fineness=fineness,
                            currency=metadata["currency"],
                            unit=metadata["unit"],
                            market="Iran",
                            source_url=self.source_url,
                            retrieval_timestamp=self.retrieval_timestamp,
                            source_update_timestamp=None,
                            mode=self.mode,
                            parse_status="success",
                        )
                    )
                except (ValueError, InvalidOperation) as exc:
                    self.errors.append(
                        {
                            "table": name,
                            "instrument_id": instrument,
                            "reason": "invalid_row",
                            "detail": str(exc),
                        }
                    )
        for name in TABLES:
            if name not in found:
                self.errors.append({"table": name, "reason": "missing_table"})
        return quotes

    def get_currency_and_unit(self, url: str, timeout: int = 15):
        self.read_html_page_content(url, timeout)
        if not self.content.strip():
            raise ValueError("Load nonempty content first")
        soup = BeautifulSoup(self.content, "lxml")
        unit = None
        currency = None
        for label in soup.find_all("span", class_="label"):
            if "واحد حجمی :" in label.get_text(strip=True):
                value = label.find_next_sibling("span", class_="value")

                if value is not None:
                    unit = value.get_text(strip=True).strip('"')

            if "واحد پولی :" in label.get_text(strip=True):
                value = label.find_next_sibling("span", class_="value")

                if value is not None:
                    currency = value.get_text(strip=True).strip('"')

            if (not unit is None) and not (currency is None):
                break

        instrument = urlparse(self.source_url).path.rstrip("/").split("/")[-1]

        data = {"instrument": instrument, "currency": currency, "unit": unit}

        with open(
            f"{self.fixture_path.parent}/{instrument}.json", "w", encoding="utf-8"
        ) as file:
            json.dump(data, file, ensure_ascii=False, indent=4)

        return data


# for url in ["https://www.tgju.org/profile/geram18", "https://www.tgju.org/profile/gold_740k",
#             "https://www.tgju.org/profile/geram24", "https://www.tgju.org/profile/gold_mini_size",
#             "https://www.tgju.org/profile/mesghal", "https://www.tgju.org/profile/gold_melted_wholesale",
#             "https://www.tgju.org/profile/gold_world_futures", "https://www.tgju.org/profile/gold_17_transfer",
#             "https://www.tgju.org/profile/gold_17"]:
#     parser = HtmlParse()
#     parser.read_html_page_content(url)
#     parser.create_soup()
#     parser.get_currency_and_unit()

if __name__ == "__main__":
    parser = HtmlParse()
    tables = parser.read_table("https://www.tgju.org/currency")
    print(tables)


'https://www.tgju.org/profile/price_dollar_rl/'
'https://www.tgju.org/profile/price_dollar_rl'