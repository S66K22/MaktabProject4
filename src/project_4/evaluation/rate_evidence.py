"""Reproducible, network-blocked extraction from existing historical fixtures."""

import csv
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from project_4.tools.abstract_base_parser_class import FIXTURE_SOURCES
from project_4.tools.estjt_rate_extractor import ESTJTParser
from project_4.tools.rate_extractor import TGJUHtmlParser

ROOT = Path(__file__).resolve().parents[3]


class FixtureOnly:
    def read_html_page_content(self, url, fixture_path, timeout=15):
        data = self.read_fixture(fixture_path)
        if data["source_url"] != url:
            raise ValueError("Fixture URL mismatch")
        return data

    def _get_instrument_metadata(self, instrument, timeout):
        path = self._instrument_metadata_path(instrument)
        metadata = json.loads(path.read_text(encoding="utf-8"))
        if metadata.get("profile_html"):
            html = (self.fixture_base_path / metadata["profile_html"]).resolve()
            if not html.is_relative_to(self.fixture_base_path.resolve()):
                raise ValueError("Profile provenance path escapes fixture directory")
            if hashlib.sha256(html.read_bytes()).hexdigest() != metadata.get(
                "content_sha256"
            ):
                raise ValueError("Profile metadata evidence hash mismatch")
        return self._validate_instrument_metadata(metadata, instrument)


class FixtureTGJU(FixtureOnly, TGJUHtmlParser):
    pass


class FixtureESTJT(FixtureOnly, ESTJTParser):
    pass


def main():
    fixture_dir = ROOT / "src/data/fixtures"
    now = datetime.now(UTC)
    rows = []
    traces = []
    for filename, url in FIXTURE_SOURCES.items():
        parser = (FixtureESTJT if filename == "estjt.html" else FixtureTGJU)(
            fixture_dir
        )
        path = fixture_dir / filename
        base = {
            "fixture": filename,
            "source_url": url,
            "evaluated_at": now.isoformat(),
            "mode": "fixture",
            "current_price_claim": False,
            "fixture_sha256": (
                hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""
            ),
        }
        try:
            provenance = parser.read_fixture(filename)
            age = (now - provenance["retrieval_timestamp"]).total_seconds()
            base.update(
                retrieval_timestamp=provenance["retrieval_timestamp"].isoformat(),
                fixture_age_seconds=round(age),
                freshness=(
                    "future_timestamp"
                    if age < 0
                    else ("stale" if age > 3600 else "within_test_ttl")
                ),
                original_hash_check=(
                    "verified"
                    if provenance["metadata"].get("content_sha256")
                    else "no_original_hash"
                ),
            )
            with patch(
                "requests.sessions.Session.request",
                side_effect=AssertionError("Network forbidden in fixture evidence"),
            ):
                quotes = parser.read_table(url, filename)
            for quote in quotes:
                record = quote.model_dump(mode="json")
                metadata_evidence = {}
                if isinstance(parser, FixtureTGJU):
                    metadata = parser._get_instrument_metadata(quote.instrument_id, 15)
                    metadata_evidence = {
                        "metadata_source_url": metadata.get("source_url", ""),
                        "metadata_retrieved_at": metadata.get("retrieved_at", ""),
                        "metadata_profile_sha256": metadata.get("content_sha256", ""),
                        "metadata_provenance": (
                            "captured_profile"
                            if metadata.get("profile_html")
                            else "legacy_cache_no_profile_evidence"
                        ),
                    }
                rows.append(
                    {
                        **base,
                        **record,
                        **metadata_evidence,
                        "evidence_type": "fixture_extraction",
                        "reason": "",
                    }
                )
            for error in parser.errors:
                rows.append(
                    {
                        **base,
                        "evidence_type": "parser_diagnostic",
                        "parse_status": "failed",
                        "instrument_id": error.get("instrument_id", ""),
                        "reason": json.dumps(error, ensure_ascii=False),
                    }
                )
            traces.append(
                {
                    **base,
                    "quote_count": len(quotes),
                    "quotes": [q.model_dump(mode="json") for q in quotes],
                    "errors": parser.errors,
                }
            )
            if not quotes and not parser.errors:
                rows.append(
                    {
                        **base,
                        "evidence_type": "parser_diagnostic",
                        "parse_status": "failed",
                        "reason": "No quotes and no diagnostics",
                    }
                )
        except (OSError, ValueError, AssertionError) as exc:
            rows.append(
                {
                    **base,
                    "evidence_type": "fixture_failure",
                    "parse_status": "failed",
                    "reason": str(exc),
                }
            )
    report = ROOT / "reports/phase-0-rate-extraction.csv"
    report.parent.mkdir(exist_ok=True)
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with report.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    with (report.parent / "phase-0-rate-extraction-traces.jsonl").open(
        "w", encoding="utf-8"
    ) as fp:
        for trace in traces:
            fp.write(json.dumps(trace, ensure_ascii=False) + "\n")
    from collections import Counter

    print(dict(Counter(row["evidence_type"] for row in rows)))
    print(report)


if __name__ == "__main__":
    main()
