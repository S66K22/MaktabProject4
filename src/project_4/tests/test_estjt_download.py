import hashlib
import json
from unittest.mock import Mock

import pytest
from bs4 import BeautifulSoup

from project_4.utils.estjt_download import Downloader


def test_article_boundary_and_urls(tmp_path):
    d = Downloader(tmp_path)
    try:
        html = '<h1>Notice</h1><div class="entry-content"><img src="/page.jpg"><img src="https://elsewhere.example/x.jpg"></div><aside><img src="/sidebar.jpg"></aside>'
        result = d.parse_notice(
            BeautifulSoup(html, "html.parser"), "https://www.estjt.ir/2025/01/01/test/"
        )
        assert result[3] == ["https://www.estjt.ir/page.jpg"]
        for url in [
            "http://www.estjt.ir/x",
            "https://www.estjt.ir:9999/x",
            "https://elsewhere.example/x",
        ]:
            assert not d.same_site(url)
            with pytest.raises(ValueError):
                d.get(url)
    finally:
        d.session.close()


def test_rerun_failure_preserves_complete_metadata(tmp_path):
    d = Downloader(tmp_path)
    url = "https://www.estjt.ir/2025/01/01/test/"
    folder = tmp_path / hashlib.sha256(url.encode()).hexdigest()[:16]
    folder.mkdir()
    old = [
        {"image_url": "https://www.estjt.ir/one.jpg", "downloaded_at": "original"},
        {"image_url": "https://www.estjt.ir/two.jpg", "downloaded_at": "original"},
    ]
    metadata = folder / "metadata.json"
    metadata.write_text(json.dumps(old))
    image = folder / "one.jpg"
    image.write_bytes(b"cached")
    d.soup = Mock()
    d.category_pages = Mock(return_value=[])
    d.category_links = Mock(return_value=[url])
    d.parse_notice = Mock(
        return_value=("title", None, "raw date", [r["image_url"] for r in old])
    )
    d.download_image = Mock(
        side_effect=[
            image.relative_to(tmp_path).as_posix(),
            ValueError("second page failed"),
        ]
    )
    d._image_downloaded_at = None
    d.run()
    assert json.loads(metadata.read_text()) == old
    assert json.loads((tmp_path / "errors.json").read_text())


def test_corrupt_manifest_input_does_not_prevent_cleanup(tmp_path):
    folder = tmp_path / "bad"
    folder.mkdir()
    (folder / "metadata.json").write_text("invalid")
    d = Downloader(tmp_path)
    d.session = Mock()
    d.soup = Mock()
    d.category_links = Mock(return_value=[])
    d.category_pages = Mock(return_value=[])
    d.run()
    d.session.close.assert_called_once()
    assert json.loads((tmp_path / "manifest.json").read_text()) == []
    assert len(json.loads((tmp_path / "errors.json").read_text())) == 1


def test_estjt_theme_container_and_header_date(tmp_path):
    d = Downloader(tmp_path)
    try:
        html = '<div class="content tbox"><header><h1>Notice</h1><div class="date">15 MONTH 1404 - 11:10</div></header><div class="text"><img src="/notice.jpg"></div></div><aside><img src="/sidebar.jpg"></aside>'
        title, _, _, images = d.parse_notice(
            BeautifulSoup(html, "html.parser"), "https://www.estjt.ir/2026/01/05/test/"
        )
        assert title == "Notice"
        assert images == ["https://www.estjt.ir/notice.jpg"]
    finally:
        d.session.close()
