"""Download ESTJT notice images and metadata; no OCR or vector ingestion.

Install: pip install requests beautifulsoup4
Run: python estjt_download.py --output estjt_notices
Small first run: python estjt_download.py --output estjt_notices --max-notices 2
"""

import argparse
import hashlib
import json
import logging
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup, Tag
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

START_URL = "https://www.estjt.ir/category/notices-and-circulars/"
POST_PATH = re.compile(r"^/\d{4}/\d{2}/\d{2}/")
IMAGE_PATH = re.compile(r"\.(?:jpe?g|png|webp|tiff?|bmp)(?:$|\?)", re.IGNORECASE)
LOG = logging.getLogger("estjt")


def write_json(path, data):
    """Replace JSON atomically so an interrupted run leaves the previous file."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)


class PacedRetry(Retry):
    def sleep(self, response=None):
        super().sleep(response)
        time.sleep(self.backoff_factor)


class Downloader:
    def __init__(self, output, delay=1.0):
        self.output = Path(output).resolve()
        self.output.mkdir(parents=True, exist_ok=True)
        if delay < 0:
            raise ValueError("delay must be nonnegative")
        self.delay = delay
        self.last_request = 0.0
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "ESTJTNoticeDownloader/1.0"})
        retry = PacedRetry(
            total=3,
            backoff_factor=max(delay, 1.0),
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            respect_retry_after_header=True,
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def get(self, url, **kwargs):
        if not self.same_site(url):
            raise ValueError(f"URL outside permitted HTTPS site: {url}")
        remaining = self.delay - (time.monotonic() - self.last_request)
        if remaining > 0:
            time.sleep(remaining)
        self.last_request = time.monotonic()
        response = self.session.get(
            url, timeout=(10, 60), allow_redirects=False, **kwargs
        )
        if 300 <= response.status_code < 400:
            response.close()
            raise ValueError(f"Redirect requires explicit URL review: {url}")
        response.raise_for_status()
        return response

    def soup(self, url):
        with self.get(url) as response:
            content = response.content
            folder = self.output / "_pages"
            folder.mkdir(exist_ok=True)
            key = hashlib.sha256(url.encode()).hexdigest()
            (folder / f"{key}.html").write_bytes(content)
            write_json(
                folder / f"{key}.json",
                {
                    "source_url": url,
                    "retrieved_at": datetime.now(UTC).isoformat(),
                    "content_sha256": hashlib.sha256(content).hexdigest(),
                    "content_type": response.headers.get("Content-Type"),
                },
            )
            return BeautifulSoup(content, "html.parser")

    @staticmethod
    def same_site(url):
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https"
            and parsed.hostname in {"estjt.ir", "www.estjt.ir"}
            and parsed.port in (None, 443)
            and not parsed.username
            and not parsed.password
        )

    def category_links(self, soup, page_url):
        # Restrict traversal to the category list, excluding sidebar/latest news.
        heading = next(
            (
                h
                for h in soup.find_all(re.compile(r"^h[1-6]$"))
                if "دسته:" in h.get_text(" ", strip=True)
                and "اطلاعیه" in h.get_text(" ", strip=True)
            ),
            None,
        )
        if heading is None:
            raise ValueError(
                f"Category heading not found: {page_url}; inspect the HTML before continuing"
            )
        links = []
        for node in heading.next_elements:
            if not isinstance(node, Tag):
                continue
            if node.name in {"h2", "h3", "h4"} and node.get_text(strip=True) in {
                "یادداشت ها",
                "آخرین مطالب",
            }:
                break
            if node.name != "a" or not node.get("href"):
                continue
            url = urljoin(page_url, node["href"]).split("#")[0]
            if (
                self.same_site(url)
                and POST_PATH.match(urlsplit(url).path)
                and url not in links
            ):
                links.append(url)
        if not links:
            raise ValueError(f"No notice links found on {page_url}")
        return links

    def category_pages(self, soup, page_url):
        pages = []
        for anchor in soup.select("a[href]"):
            url = urljoin(page_url, anchor["href"]).split("#")[0]
            if self.same_site(url) and re.fullmatch(
                r"/category/notices-and-circulars/(?:page/\d+/)?", urlsplit(url).path
            ):
                pages.append(url)
        return list(dict.fromkeys(pages))

    def parse_notice(self, soup, source_url):
        heading = soup.find("h1")
        if heading is None:
            raise ValueError(f"Notice title not found: {source_url}")
        # On this site the article follows H1 and precedes comments/sidebar.
        article = soup.select_one(".entry-content, .post-content, .article-content")
        if article is None:
            article = heading.find_parent("article")
        if article is None:
            wrapper = heading.find_parent("div", class_="content")
            if wrapper is not None and "tbox" in wrapper.get("class", []):
                article = wrapper.find("div", class_="text", recursive=False)
        if article is None:
            raise ValueError(f"Cannot identify notice article: {source_url}")
        for unwanted in article.select(
            "aside, nav, footer, .related-posts, .comments-area"
        ):
            unwanted.decompose()
        images, text_parts = [], []
        for node in article.descendants:
            if not isinstance(node, Tag):
                continue
            if re.fullmatch(r"h[1-6]", node.name or "") and node.get_text(
                strip=True
            ) in {"ثبت دیدگاه", "یادداشت ها", "آخرین مطالب"}:
                break
            if node.name in {"p", "time", "span", "div"} and not node.find(
                ["p", "span", "div", "time"]
            ):
                text_parts.append(node.get_text(" ", strip=True))
            if node.name == "img":
                url = self.image_url(node, source_url)
                if url and self.same_site(url) and url not in images:
                    images.append(url)
        stamp = soup.select_one(
            "time[datetime], meta[property='article:published_time']"
        )
        published_at = (
            (stamp.get("datetime") or stamp.get("content")) if stamp else None
        )
        header = heading.find_parent("header")
        joined = " ".join(
            text_parts + ([header.get_text(" ", strip=True)] if header else [])
        )
        # Keep the original Persian date when no machine-readable timestamp exists.
        match = re.search(
            r"[0-9۰-۹]{1,2}\s+[آ-ی]+\s+[0-9۰-۹]{4}\s*[-–]\s*[0-9۰-۹]{1,2}:[0-9۰-۹]{2}",
            joined,
        )
        published_at_raw = match.group(0) if match else None
        if not images:
            raise ValueError(f"No document images found: {source_url}")
        return heading.get_text(" ", strip=True), published_at, published_at_raw, images

    @staticmethod
    def image_url(image, source_url):
        anchor = image.find_parent("a", href=True)
        if anchor:
            linked = urljoin(source_url, anchor["href"])
            if IMAGE_PATH.search(linked):
                return linked
        candidates = []
        for attr in ("srcset", "data-srcset"):
            for item in image.get(attr, "").split(","):
                pieces = item.strip().split()
                if pieces:
                    size = (
                        float(pieces[1][:-1])
                        if len(pieces) > 1
                        and re.fullmatch(r"\d+(?:\.\d+)?[wx]", pieces[1])
                        else 0
                    )
                    candidates.append((size, pieces[0]))
        if candidates:
            return urljoin(source_url, max(candidates, key=lambda x: x[0])[1])
        for attr in ("data-src", "data-lazy-src", "src"):
            value = image.get(attr)
            if value and not value.startswith("data:"):
                return urljoin(source_url, value)
        return None

    def download_image(self, url, folder, index):
        digest = hashlib.sha256(url.encode()).hexdigest()[:12]
        suffix = Path(urlsplit(url).path).suffix.lower()
        if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}:
            suffix = ".img"
        target = folder / f"{index:03d}_{digest}{suffix}"
        downloaded = False
        if not target.exists() or target.stat().st_size == 0:
            partial = target.with_suffix(target.suffix + ".part")
            try:
                with self.get(url, stream=True) as response:
                    if (
                        not response.headers.get("Content-Type", "")
                        .lower()
                        .startswith("image/")
                    ):
                        raise ValueError(f"Expected image content: {url}")
                    size = 0
                    with partial.open("wb") as handle:
                        for chunk in response.iter_content(64 * 1024):
                            if chunk:
                                size += len(chunk)
                                if size > 25 * 1024 * 1024:
                                    raise ValueError("Image exceeds 25 MiB limit")
                                handle.write(chunk)
                if partial.stat().st_size == 0:
                    raise ValueError(f"Empty image: {url}")
                partial.replace(target)
                downloaded = True
            finally:
                partial.unlink(missing_ok=True)
        self._image_downloaded_at = (
            datetime.now(UTC).isoformat() if downloaded else None
        )
        return target.relative_to(self.output).as_posix()

    def run(self, start_url=START_URL, max_notices=100, max_pages=10):
        if max_notices is None or max_notices < 1 or max_pages < 1:
            raise ValueError("Positive max_notices and max_pages are required")
        queue, seen_pages, seen_notices = [start_url], set(), set()
        errors, count = [], 0
        try:
            while queue and len(seen_pages) < max_pages:
                page_url = queue.pop(0)
                if page_url in seen_pages:
                    continue
                seen_pages.add(page_url)
                LOG.info("Category: %s", page_url)
                soup = self.soup(page_url)
                queue.extend(
                    p
                    for p in self.category_pages(soup, page_url)
                    if p not in seen_pages
                )
                for source_url in self.category_links(soup, page_url):
                    if source_url in seen_notices:
                        continue
                    if max_notices is not None and count >= max_notices:
                        return
                    seen_notices.add(source_url)
                    count += 1
                    try:
                        title, published, raw, images = self.parse_notice(
                            self.soup(source_url), source_url
                        )
                        notice_id = hashlib.sha256(source_url.encode()).hexdigest()[:16]
                        folder = self.output / notice_id
                        folder.mkdir(exist_ok=True)
                        metadata_path = folder / "metadata.json"
                        old = (
                            json.loads(metadata_path.read_text(encoding="utf-8"))
                            if metadata_path.exists()
                            else []
                        )
                        if not isinstance(old, list):
                            raise TypeError("Notice metadata must be a list")
                        if any(
                            not isinstance(r, dict) or "image_url" not in r for r in old
                        ):
                            raise ValueError("Invalid notice metadata record")
                        previous = {r["image_url"]: r for r in old}
                        records = []
                        for index, image_url in enumerate(images, start=1):
                            local_path = self.download_image(image_url, folder, index)
                            content = (self.output / local_path).read_bytes()
                            content_hash = hashlib.sha256(content).hexdigest()
                            prior = previous.get(image_url, {})
                            if (
                                prior.get("content_sha256")
                                and prior["content_sha256"] != content_hash
                            ):
                                raise ValueError(
                                    f"Cached image hash mismatch: {image_url}"
                                )
                            records.append(
                                {
                                    "document_id": notice_id,
                                    "source_url": source_url,
                                    "title": title,
                                    "published_at": published,
                                    "published_at_raw": raw,
                                    "image_url": image_url,
                                    "local_path": local_path,
                                    "page_index": index,
                                    "downloaded_at": self._image_downloaded_at
                                    or prior.get("downloaded_at"),
                                    "content_sha256": content_hash,
                                }
                            )
                            # Save progress after each successful image.
                            if not old:
                                write_json(metadata_path, records)
                        write_json(metadata_path, records)
                        LOG.info("Saved %s image(s): %s", len(records), title)
                    except (
                        requests.RequestException,
                        ValueError,
                        TypeError,
                        OSError,
                    ) as exc:
                        LOG.error("Failed %s: %s", source_url, exc)
                        errors.append({"source_url": source_url, "error": str(exc)})
        finally:
            # Rebuild from per-notice files, preserving earlier runs and partial successes.
            try:
                records = []
                for metadata in sorted(self.output.glob("*/metadata.json")):
                    try:
                        data = json.loads(metadata.read_text(encoding="utf-8"))
                        if not isinstance(data, list) or any(
                            not isinstance(r, dict) for r in data
                        ):
                            raise ValueError("Invalid metadata records")
                        records.extend(data)
                    except (ValueError, OSError) as exc:
                        errors.append({"source_url": str(metadata), "error": str(exc)})
                write_json(self.output / "manifest.json", records)
                write_json(self.output / "errors.json", errors)
            finally:
                self.session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("estjt_notices"))
    parser.add_argument("--max-notices", type=int, default=100)
    parser.add_argument("--max-pages", type=int, default=10)
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args()
    if args.delay < 0 or (args.max_notices is not None and args.max_notices < 1):
        parser.error("--delay must be nonnegative and --max-notices must be positive")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    Downloader(args.output, args.delay).run(
        max_notices=args.max_notices, max_pages=args.max_pages
    )
