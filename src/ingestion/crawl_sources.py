"""Reproduce bounded crawling or audit existing artifacts (default: offline)."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from bs4 import BeautifulSoup

from project_4.utils.estjt_download import Downloader

ROOT = Path(__file__).resolve().parents[2]


def verify(output):
    rows = []
    for metadata in sorted(output.glob("*/metadata.json")):
        try:
            records = json.loads(metadata.read_text(encoding="utf-8"))
            if not isinstance(records, list):
                raise TypeError("Expected metadata list")
            for record in records:
                path = (output / record["local_path"]).resolve()
                if not path.is_relative_to(output.resolve()):
                    raise ValueError("Image path escapes output directory")
                present = path.is_file() and path.stat().st_size > 0
                actual = (
                    hashlib.sha256(path.read_bytes()).hexdigest() if present else ""
                )
                expected = record.get("content_sha256")
                rows.append(
                    {
                        "artifact": str(path),
                        "kind": "image",
                        "status": (
                            "missing"
                            if not present
                            else (
                                "no_recorded_hash"
                                if not expected
                                else ("pass" if expected == actual else "hash_mismatch")
                            )
                        ),
                        "actual_sha256": actual,
                        "detail": "downloaded_at=" + str(record.get("downloaded_at")),
                    }
                )
        except (OSError, ValueError, KeyError, TypeError) as exc:
            rows.append(
                {
                    "artifact": str(metadata),
                    "kind": "metadata",
                    "status": "error",
                    "detail": str(exc),
                }
            )
    notices = 0
    for html in sorted((output / "_pages").glob("*.html")):
        try:
            provenance = json.loads(
                html.with_suffix(".json").read_text(encoding="utf-8")
            )
            content = html.read_bytes()
            actual = hashlib.sha256(content).hexdigest()
            if actual != provenance.get("content_sha256"):
                raise ValueError("HTML hash mismatch")
            url = provenance["source_url"]
            # Only article pages, not category pages, can verify notice selectors.
            from urllib.parse import urlsplit

            from project_4.utils.estjt_download import POST_PATH

            if not POST_PATH.match(urlsplit(url).path):
                continue
            notices += 1
            parser = Downloader.__new__(Downloader)
            title, _, _, images = parser.parse_notice(
                BeautifulSoup(content, "html.parser"), url
            )
            rows.append(
                {
                    "artifact": str(html),
                    "kind": "notice_html",
                    "status": "pass",
                    "actual_sha256": actual,
                    "detail": f"title_present={bool(title)}; images={len(images)}; requires visual adjudication",
                }
            )
        except (OSError, ValueError, KeyError, TypeError) as exc:
            rows.append(
                {
                    "artifact": str(html),
                    "kind": "notice_html",
                    "status": "error",
                    "detail": str(exc),
                }
            )
    if not notices:
        rows.append(
            {
                "artifact": str(output / "_pages"),
                "kind": "notice_html",
                "status": "not_verified",
                "detail": "No saved notice HTML with provenance available",
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "src/data/estjt_notices")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Explicitly run a network crawl within externally approved scope",
    )
    parser.add_argument("--max-notices", type=int, default=2)
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument(
        "--report", type=Path, default=ROOT / "reports/phase-0-crawler-verification.csv"
    )
    args = parser.parse_args()
    if not args.output.is_dir() and not args.live:
        parser.error("Existing output directory required for offline verification")
    if args.live:
        Downloader(args.output, args.delay).run(
            max_notices=args.max_notices, max_pages=args.max_pages
        )
    rows = verify(args.output)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(
            fp, fieldnames=["artifact", "kind", "status", "actual_sha256", "detail"]
        )
        writer.writeheader()
        writer.writerows(rows)
    from collections import Counter

    print(dict(Counter(row["status"] for row in rows)))
    print("Report:", args.report)


if __name__ == "__main__":
    main()
