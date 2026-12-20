import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.documents import Document

from project_4.ingestion.load_documents import load_notice_documents


class TestLoadNoticeDocuments(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.root_dir = Path(self.temp_dir.name) / "notices"
        self.root_dir.mkdir()

    @staticmethod
    def write_json(path: Path, data):
        path.write_text(
            json.dumps(data, ensure_ascii=False),
            encoding="utf-8",
        )

    def create_notice(
        self,
        folder: str,
        pages: list[tuple[str, str]],
    ) -> tuple[Path, list[dict]]:
        """Create OCR files and matching metadata for a notice."""
        notice_dir = self.root_dir / folder
        notice_dir.mkdir(parents=True, exist_ok=True)

        records = []

        for page_index, (filename, text) in enumerate(pages, start=1):
            image_filename = f"{filename}.jpg"

            self.write_json(
                notice_dir / f"{filename}.json",
                {
                    "source_file": image_filename,
                    "folder": folder,
                    "model": "test-ocr-model",
                    "data": {"full_text": text},
                },
            )

            records.append(
                {
                    "document_id": folder,
                    "source_url": f"https://example.com/notices/{folder}",
                    "title": f"اطلاعیه {folder}",
                    "published_at": "2020-06-13T04:20:15+00:00",
                    "image_url": (f"https://example.com/images/{image_filename}"),
                    "local_path": f"{folder}/{image_filename}",
                    "page_index": page_index,
                }
            )

        self.write_json(notice_dir / "metadata.json", records)
        return notice_dir, records

    def test_loads_text_and_metadata(self):
        text = "حداقل عیار مجاز طلای آبشده ۷۳۵ است."
        notice_dir, records = self.create_notice(
            "notice_a",
            [("page_01", text)],
        )

        documents = load_notice_documents(self.root_dir)

        self.assertEqual(len(documents), 1)
        document = documents[0]

        self.assertIsInstance(document, Document)
        self.assertEqual(document.page_content, text)

        for key, value in records[0].items():
            with self.subTest(metadata_key=key):
                self.assertEqual(document.metadata[key], value)

        self.assertEqual(
            document.metadata["ocr_model"],
            "test-ocr-model",
        )

        # The original JSONLoader metadata should remain available.
        source = Path(document.metadata["source"]).resolve()
        self.assertEqual(
            source,
            (notice_dir / "page_01.json").resolve(),
        )

    def test_matches_each_page_to_its_own_metadata(self):
        notice_dir, records = self.create_notice(
            "notice_a",
            [
                ("page_01", "متن صفحه اول"),
                ("page_02", "متن صفحه دوم"),
            ],
        )

        # Reverse metadata order to ensure matching is based on paths.
        self.write_json(
            notice_dir / "metadata.json",
            list(reversed(records)),
        )

        documents = load_notice_documents(self.root_dir)
        by_text = {doc.page_content: doc for doc in documents}

        self.assertEqual(len(documents), 2)
        self.assertTrue(all(isinstance(doc, Document) for doc in documents))

        first = by_text["متن صفحه اول"]
        second = by_text["متن صفحه دوم"]

        self.assertEqual(first.metadata["page_index"], 1)
        self.assertEqual(
            first.metadata["local_path"],
            "notice_a/page_01.jpg",
        )

        self.assertEqual(second.metadata["page_index"], 2)
        self.assertEqual(
            second.metadata["local_path"],
            "notice_a/page_02.jpg",
        )

    def test_discovers_nested_notice_directories(self):
        self.create_notice(
            "year_2020/notice_a",
            [("page_01", "اطلاعیه داخل پوشه تو در تو")],
        )

        documents = load_notice_documents(self.root_dir)

        self.assertEqual(len(documents), 1)
        self.assertEqual(
            documents[0].metadata["document_id"],
            "year_2020/notice_a",
        )

    def test_respects_limit_within_one_notice(self):
        self.create_notice(
            "notice_a",
            [
                ("page_01", "صفحه اول"),
                ("page_02", "صفحه دوم"),
                ("page_03", "صفحه سوم"),
            ],
        )

        documents = load_notice_documents(
            self.root_dir,
            max_documents=1,
        )

        self.assertEqual(len(documents), 1)
        self.assertEqual(documents[0].page_content, "صفحه اول")

    def test_respects_limit_across_notice_directories(self):
        for index in range(3):
            self.create_notice(
                f"notice_{index}",
                [("page_01", f"متن اطلاعیه {index}")],
            )

        documents = load_notice_documents(
            self.root_dir,
            max_documents=2,
        )

        self.assertEqual(len(documents), 2)
        self.assertEqual(
            [doc.metadata["document_id"] for doc in documents],
            ["notice_0", "notice_1"],
        )

    def test_returns_all_documents_when_limit_exceeds_count(self):
        self.create_notice(
            "notice_a",
            [
                ("page_01", "صفحه اول"),
                ("page_02", "صفحه دوم"),
            ],
        )

        documents = load_notice_documents(
            self.root_dir,
            max_documents=10,
        )

        self.assertEqual(len(documents), 2)

    def test_skipped_file_does_not_consume_document_limit(self):
        notice_dir, records = self.create_notice(
            "notice_a",
            [
                ("page_01", "بدون متادیتا"),
                ("page_02", "دارای متادیتا"),
            ],
        )

        self.write_json(
            notice_dir / "metadata.json",
            [records[1]],
        )

        with redirect_stdout(io.StringIO()):
            documents = load_notice_documents(
                self.root_dir,
                max_documents=1,
            )

        self.assertEqual(len(documents), 1)
        self.assertEqual(
            documents[0].page_content,
            "دارای متادیتا",
        )

    def test_skips_missing_metadata_match(self):
        notice_dir, _ = self.create_notice(
            "notice_a",
            [("page_01", "متن اطلاعیه")],
        )
        self.write_json(notice_dir / "metadata.json", [])

        with redirect_stdout(io.StringIO()):
            documents = load_notice_documents(self.root_dir)

        self.assertEqual(documents, [])

    def test_skips_duplicate_metadata_matches(self):
        notice_dir, records = self.create_notice(
            "notice_a",
            [("page_01", "متن اطلاعیه")],
        )
        self.write_json(
            notice_dir / "metadata.json",
            [records[0], records[0]],
        )

        with redirect_stdout(io.StringIO()):
            documents = load_notice_documents(self.root_dir)

        self.assertEqual(documents, [])

    def test_empty_root_returns_empty_list(self):
        documents = load_notice_documents(self.root_dir)

        self.assertEqual(documents, [])

    def test_metadata_only_folder_returns_empty_list(self):
        self.create_notice("notice_a", [])

        documents = load_notice_documents(self.root_dir)

        self.assertEqual(documents, [])

    def test_missing_directory_raises(self):
        missing_dir = self.root_dir / "does_not_exist"

        with self.assertRaises(FileNotFoundError):
            load_notice_documents(missing_dir)

    def test_file_used_as_root_raises(self):
        file_path = self.root_dir / "file.json"
        self.write_json(file_path, {})

        with self.assertRaises(FileNotFoundError):
            load_notice_documents(file_path)

    def test_nonpositive_limit_raises(self):
        for limit in (0, -1, -100):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    load_notice_documents(
                        self.root_dir,
                        max_documents=limit,
                    )

    def test_invalid_ocr_json_raises(self):
        notice_dir, _ = self.create_notice(
            "notice_a",
            [("page_01", "متن اطلاعیه")],
        )
        (notice_dir / "page_01.json").write_text(
            "{invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(json.JSONDecodeError):
            load_notice_documents(self.root_dir)

    def test_invalid_metadata_json_raises(self):
        notice_dir, _ = self.create_notice(
            "notice_a",
            [("page_01", "متن اطلاعیه")],
        )
        (notice_dir / "metadata.json").write_text(
            "{invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(json.JSONDecodeError):
            load_notice_documents(self.root_dir)

    def test_missing_optional_ocr_model_becomes_none(self):
        notice_dir, _ = self.create_notice(
            "notice_a",
            [("page_01", "متن اطلاعیه")],
        )

        ocr_path = notice_dir / "page_01.json"
        ocr_data = json.loads(ocr_path.read_text(encoding="utf-8"))
        del ocr_data["model"]
        self.write_json(ocr_path, ocr_data)

        documents = load_notice_documents(self.root_dir)

        self.assertEqual(len(documents), 1)
        self.assertIn("ocr_model", documents[0].metadata)
        self.assertIsNone(documents[0].metadata["ocr_model"])


if __name__ == "__main__":
    unittest.main()
