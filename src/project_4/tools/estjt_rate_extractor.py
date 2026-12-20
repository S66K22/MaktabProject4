"""ESTJT gold and coin quotes, with isolated row diagnostics."""

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from bs4 import BeautifulSoup

from project_4.domain.quote_result import QuoteResult
from project_4.tools.abstract_base_parser_class import (FIXTURE_NAMES,
                                                        FIXTURE_SOURCES,
                                                        BaseParser)
from project_4.utils.utils import normalize

ESTJT_URL = FIXTURE_SOURCES[FIXTURE_NAMES["gold-coin"]]

# Source-specific instrument IDs, asset, purity and unit. These are not TGJU IDs.
# Retain the supplied purity/unit assumptions until verified against source specs.
INSTRUMENTS = {
    normalize(label): (instrument, asset, purity, unit)
    for label, instrument, asset, purity, unit in (
        ("انس طلا", "gold_ounce", "gold", 24, "انس"),
        ("مظنه تهران", "tehran_mesghal", "gold", 18, "مثقال"),
        ("طلا ۱۸ عیار", "gold_18", "gold", 18, "گرم"),
        ("طلای ۲۴ عیار", "gold_24", "gold", 24, "گرم"),
        ("سکه طرح جدید", "coin_new", "coin", None, "عدد"),
        ("سکه طرح قدیم", "coin_old", "coin", None, "عدد"),
        ("نیم سکه", "coin_half", "coin", None, "عدد"),
        ("ربع سکه", "coin_quarter", "coin", None, "عدد"),
        ("سکه گرمی", "coin_gram", "coin", None, "عدد"),
    )
}
ALLOWED_NAMES = list(INSTRUMENTS)
PURITIES = {name: spec[2] for name, spec in INSTRUMENTS.items()}
UNITS = {name: spec[3] for name, spec in INSTRUMENTS.items()}

SECTION_SELECTORS = {
    "gold": "div.instant-price.instant-price-gold",
    "coin": "div.instant-price.instant-price-coin",
}
TIME_SELECTOR = "p.text-center.mt-4.mb-0"


def _parse_estjt_amount(raw_amount: str, *, is_usd: bool) -> Decimal:
    """Handle ESTJT's use of Arabic decimal marks as digit-group separators.

    Repeated Arabic marks must form valid groups of three. A single such
    mark in a three-digit grouped toman price is treated as grouping;
    for USD, a single mark retains its decimal meaning.
    """
    text = normalize(raw_amount).replace("$", "").strip()
    grouped = re.fullmatch(r"[0-9]{1,3}(?:٫[0-9]{3})+", text)
    if text.count("٫") > 1:
        if grouped is None:
            raise ValueError("Invalid ESTJT thousands grouping")
        text = text.replace("٫", "")
    elif not is_usd and grouped is not None:
        text = text.replace("٫", "")
    else:
        text = text.replace("٫", ".")
    amount = Decimal(text.replace(",", "").replace("٬", ""))
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Price must be finite and positive")
    return amount


class ESTJTParser(BaseParser):
    def read_table(
        self, url: str, fixture_path: str | Path, timeout: int = 15
    ) -> list[QuoteResult]:
        self.records, self.errors = [], []
        if url != ESTJT_URL:
            raise ValueError(f"Unsupported market URL: {url}")

        data = self.read_html_page_content(url, fixture_path, timeout)
        if not data["content"].strip():
            raise ValueError("Load nonempty content first")
        soup = BeautifulSoup(data["content"], "lxml")
        quotes, found, seen = [], set(), set()

        for asset, selector in SECTION_SELECTORS.items():
            div = soup.select_one(selector)
            if div is None:
                self.errors.append({"table": asset, "reason": "missing_table"})
                continue
            heading = div.select_one("header h2")
            title = heading.get_text(" ", strip=True) if heading else asset
            title = title or asset
            time_element = div.select_one(TIME_SELECTOR)
            source_time = (
                time_element.get_text(" ", strip=True) if time_element else None
            )
            tables = div.find_all("table")
            if not tables:
                self.errors.append({"table": title, "reason": "missing_table"})
                continue

            for table in tables:
                for row in table.find_all("tr"):
                    cells = row.find_all(["th", "td"], recursive=False)
                    if not cells or row.find_parent("thead") is not None:
                        continue
                    # Unrecognized labels include ordinary column headers.
                    values = [cell.get_text(" ", strip=True) for cell in cells]
                    name = normalize(values[0])
                    if name not in INSTRUMENTS:
                        continue
                    instrument, expected_asset, purity, unit = INSTRUMENTS[name]
                    if expected_asset != asset:
                        continue
                    found.add(name)
                    try:
                        # Only label and price are required; other columns are unused.
                        if len(values) < 2:
                            raise ValueError("Incomplete row")
                        if instrument in seen:
                            raise ValueError("Duplicate instrument")
                        raw_amount = normalize(values[1])
                        # Preserve the source convention from the original parser:
                        # a dollar symbol denotes USD; unmarked prices are tomans.
                        is_usd = "$" in raw_amount
                        amount = _parse_estjt_amount(raw_amount, is_usd=is_usd)
                        currency = "دلار" if is_usd else "تومان"
                        record = dict(
                            instrument_id=instrument,
                            source_label=name,
                            table_name=title,
                            amount=amount,
                            source_time_raw=source_time,
                        )
                        self.records.append(record)
                        if (
                            data["retrieval_timestamp"] is None
                            or not data["source_url"]
                        ):
                            self.errors.append(
                                {
                                    "instrument_id": instrument,
                                    "table": title,
                                    "reason": "missing_retrieval_provenance",
                                }
                            )
                            continue
                        quote = QuoteResult(
                            **record,
                            asset=asset,
                            currency=currency,
                            unit=unit,
                            purity=purity,
                            market="Iran",
                            source_url=data["source_url"],
                            retrieval_timestamp=data["retrieval_timestamp"],
                            source_update_timestamp=None,
                            mode=data["mode"],
                            parse_status="success",
                        )
                        quotes.append(quote)
                        seen.add(instrument)
                    except (ValueError, InvalidOperation) as exc:
                        self.errors.append(
                            {
                                "table": title,
                                "instrument_id": instrument,
                                "reason": "invalid_row",
                                "detail": str(exc),
                            }
                        )

        for name, (instrument, asset, _, _) in INSTRUMENTS.items():
            if name not in found:
                self.errors.append(
                    {
                        "table": asset,
                        "instrument_id": instrument,
                        "source_label": name,
                        "reason": "missing_instrument",
                    }
                )
        return quotes


if __name__ == "__main__":
    parser = ESTJTParser()
    print(parser.read_table(ESTJT_URL, FIXTURE_NAMES["gold-coin"]))
