"""Capture missing TGJU profile metadata with source HTML and provenance."""

import csv
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

from project_4.tools.rate_extractor import TGJUHtmlParser

ROOT = Path(__file__).resolve().parents[3]


def main():
    fixtures = ROOT / "src/data/fixtures"
    report = ROOT / "reports/phase-0-rate-extraction.csv"
    with report.open(encoding="utf-8", newline="") as fp:
        instruments = list(
            dict.fromkeys(
                row["instrument_id"]
                for row in csv.DictReader(fp)
                if row["evidence_type"] == "parser_diagnostic"
                and row.get("instrument_id")
            )
        )
    results = []
    for instrument in instruments:
        parser = TGJUHtmlParser(fixtures)
        # Validate before building a request URL or writing a path.
        metadata_path = parser._instrument_metadata_path(instrument)
        url = f"https://www.tgju.org/profile/{instrument}"
        try:
            if metadata_path.exists():
                raise ValueError("Cache already exists; inspect instead of overwriting")
            time.sleep(1)
            response = requests.get(url, timeout=(10, 25), allow_redirects=False)
            response.raise_for_status()
            if response.status_code != 200 or "text/html" not in response.headers.get(
                "Content-Type", ""
            ):
                raise ValueError("Expected HTTP 200 HTML profile without redirects")
            content = response.content
            captured = datetime.now(UTC)
            parser.read_html_page_content = lambda *a, content=content, url=url, captured=captured, **kw: {
                "content": content,
                "mode": "live",
                "source_url": url,
                "retrieval_timestamp": captured,
            }
            metadata = parser.get_currency_and_unit(url, f"{instrument}.html")
            folder = fixtures / "profiles"
            folder.mkdir(exist_ok=True)
            html = folder / f"{instrument}.html"
            html.write_bytes(content)
            provenance = {
                "source_url": url,
                "retrieved_at": captured.isoformat(),
                "content_sha256": hashlib.sha256(content).hexdigest(),
                "content_type": response.headers.get("Content-Type"),
                "profile_html": str(html.relative_to(fixtures)),
            }
            html.with_suffix(".json").write_text(
                json.dumps(provenance, indent=2), encoding="utf-8"
            )
            metadata_path.write_text(
                json.dumps({**metadata, **provenance}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            results.append(
                {
                    "instrument_id": instrument,
                    "source_url": url,
                    "status": "captured",
                    "detail": "Currency/unit extracted; profile HTML retained",
                }
            )
            print(instrument, "captured", flush=True)
        except (requests.RequestException, OSError, ValueError) as exc:
            results.append(
                {
                    "instrument_id": instrument,
                    "source_url": url,
                    "status": "failed",
                    "detail": str(exc),
                }
            )
            print(
                instrument,
                "failed:",
                str(exc).encode("ascii", "backslashreplace").decode(),
                flush=True,
            )
    with (ROOT / "reports/phase-0-profile-metadata-capture.csv").open(
        "w", encoding="utf-8", newline=""
    ) as fp:
        writer = csv.DictWriter(
            fp, fieldnames=["instrument_id", "source_url", "status", "detail"]
        )
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main()
