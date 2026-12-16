"""Shared HTTP retrieval, fixture persistence and parser contract."""

import hashlib
import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

import requests

if TYPE_CHECKING:
    from project_4.domain.quote_result import QuoteResult

FIXTURE_NAMES = {
    "gold": "gold-chart.html",
    "currency": "currency.html",
    "coin": "coin.html",
    "gold-coin": "estjt.html",
}
FIXTURE_SOURCES = {
    FIXTURE_NAMES["gold"]: "https://www.tgju.org/gold-chart",
    FIXTURE_NAMES["currency"]: "https://www.tgju.org/currency",
    FIXTURE_NAMES["coin"]: "https://www.tgju.org/coin",
    FIXTURE_NAMES["gold-coin"]: "https://www.estjt.ir/",
}


TABLES_BY_URL = {
    FIXTURE_SOURCES[FIXTURE_NAMES["gold"]]: (
        "قیمت طلا",
        "مظنه / مثقال طلا",
        "قیمت آبشده",
    ),
    FIXTURE_SOURCES[FIXTURE_NAMES["currency"]]: ("عنوان",),
    FIXTURE_SOURCES[FIXTURE_NAMES["coin"]]: ("قیمت نقدی", "قیمت تک فروشی"),
}
# Keep the aggregate for compatibility; parsing uses TABLES_BY_URL.
TABLES = tuple(name for names in TABLES_BY_URL.values() for name in names)


class BaseParser(ABC):
    """Share retrieval and diagnostics; subclasses own source-specific parsing."""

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

    def read_html_page_content(
        self, url: str, fixture_path: str | Path, timeout: int = 15
    ) -> dict:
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
                # Write provenance first: a partial update is detectable by its hash.
                resolved_path.with_suffix(".json").write_text(
                    json.dumps(
                        {
                            "source_url": url,
                            "retrieved_at": retrieval_timestamp.isoformat(),
                            "content_sha256": hashlib.sha256(content).hexdigest(),
                        }
                    ),
                    encoding="utf-8",
                )
                resolved_path.write_bytes(content)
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

    def read_fixture(self, fixture_path: str | Path) -> dict:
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

        # Old fixtures remain readable; new ones detect mismatched HTML/provenance.
        if (
            "content_sha256" in metadata
            and metadata["content_sha256"] != hashlib.sha256(content).hexdigest()
        ):
            raise ValueError("Fixture content does not match provenance checksum")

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

    @abstractmethod
    def read_table(
        self, url: str, fixture_path: str | Path, timeout: int = 15
    ) -> "list[QuoteResult]":
        """Return validated quotes; collect row-level diagnostics in self.errors."""
        raise NotImplementedError
