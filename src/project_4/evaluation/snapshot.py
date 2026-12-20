import hashlib
import json
from pathlib import Path

from langchain_core.documents import Document


def save_chunk_snapshot(
    chunks: list[Document],
    output_path: Path,
) -> None:
    if not isinstance(chunks, list):
        raise TypeError("chunk must be list")
    if not all(isinstance(chunk, Document) for chunk in chunks):
        raise TypeError("All chunks must be Document type")

    records = []
    seen_ids = set()

    for chunk in chunks:
        record = {"page_content": chunk.page_content, "metadata": dict(chunk.metadata)}

        identity = {
            "document_id": chunk.metadata["document_id"],
            "local_path": chunk.metadata["local_path"],
            "start_index": chunk.metadata["start_index"],
            "page_content": chunk.page_content,
        }

        serialized = json.dumps(identity, ensure_ascii=False, sort_keys=True)
        chunk_id = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

        if chunk_id in seen_ids:
            raise ValueError(f"Duplicate chunk: {chunk_id}")

        seen_ids.add(chunk_id)

        record["chunk_id"] = chunk_id

        records.append(record)

    snapshot = {
        "schema_version": 1,
        "chunk_count": len(records),
        "chunks": records,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, encoding="utf-8", mode="x") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2)
