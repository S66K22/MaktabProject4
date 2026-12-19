import json
from pathlib import Path

from langchain_community.document_loaders import JSONLoader
from langchain_core.documents import Document

ROOT_DIR = Path("src/data/estjt_notices")
DOCUMENTS_MAX = 1024


def read_json(path: Path):
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def load_notice_documents(root_dir: Path, max_documents: int = 1024) -> list[Document]:
    if not root_dir.is_dir():
        raise FileNotFoundError(f"Directory not found: {root_dir.resolve()}")
    if max_documents < 1:
        raise ValueError("max_documents must be positive")

    all_documents: list[Document] = []

    for metadata_path in sorted(root_dir.rglob("metadata.json")):
        notice_dir = metadata_path.parent
        metadata_records = read_json(metadata_path)

        for ocr_path in sorted(notice_dir.glob("*.json")):
            if ocr_path.name == "metadata.json":
                continue

            ocr_data = read_json(ocr_path)
            expected_path = Path(ocr_data["folder"]) / ocr_data["source_file"]

            matches = [
                record
                for record in metadata_records
                if Path(record["local_path"]) == expected_path
            ]

            if len(matches) != 1:
                print(
                    f"Skipping {ocr_path}: "
                    f"expected one metadata match, found {len(matches)}"
                )
                continue

            matched_metadata = matches[0]

            loader = JSONLoader(
                file_path=ocr_path,
                jq_schema=".data.full_text",
                text_content=True,
            )
            documents = loader.load()

            for document in documents:
                document.metadata.update(matched_metadata)
                document.metadata["ocr_model"] = ocr_data.get("model")

            all_documents.extend(documents)
            if len(all_documents) >= max_documents:
                return all_documents

    return all_documents
