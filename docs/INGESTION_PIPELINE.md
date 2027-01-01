# Phase 2 ingestion

Run commands from the repository root in the project environment. All reads are local.
The original Phase 0 loader remains available for reproducing that prototype.

## Production inputs

Only use sources with documented permission. The importer checks SOURCE_REGISTER.csv
for a unique source ID, permission_status and reuse_status both marked approved,
plus nonempty permission_evidence. Source owners or the project lead must confirm
the permitted uses. No registered source had that status during the demo.

Place privacy-reviewed files and manifest.json in src/data/reviewed/ (ignored by Git).
The manifest is a JSON array. Each entry supplies file (relative path), source_id,
document_id, title, language, retrieved_at (timestamp with zone), optional published_at,
privacy_reviewed (true), and reviewed_sha256 (SHA-256 of reviewed file bytes).
Review all text and metadata for names, contacts and secrets before signing off.
The hash detects changes after review. The program cannot verify a human attestation.

- UTF-8 .txt and .md files are single text blocks. Markdown headings and numbered Persian articles and clauses provide section boundaries.
- For digital PDF files, pdfplumber separates ruled tables from page text. Check the first row for headers and inspect captions beginning with Table or جدول. Merged cells, unruled tables and right-to-left extraction need visual review. Image-only pages require OCR first.
- For an Estjt image, supply a redacted UTF-8 .txt transcription, notice (the exact local_path from metadata.json), ocr_quality (review notes) and document_hash (common hash of the document version). Use one entry per page. The importer checks the image and notice permissions separately, joins the stored OCR and metadata, and uses the recorded title, dates, page and OCR model. It does not transmit scans to a provider.

## Run and verify

1. Run `python -m project_4.evaluation.phase2 --approved` to compare both splitters on the same reviewed files. Inspect outputs/phase2/approved/comparison.json and both JSONL files. Questions missing source coverage count as misses.
2. Run `python -m project_4.ingestion.phase2` to export the structure-aware candidate after review. The destination is data/processed/chunks.jsonl. Each record is validated against CHUNK_METADATA_SCHEMA.json. Empty and duplicate exports fail before replacing output.
3. Each offset is relative to the extracted text block, excluding the end position. Use document version, page and table ID with the index. The search input includes section path, table headers and caption. The stored body retains its offsets. Check long table rows that exceed the hard size limit.

For an offline exercise use `python -m project_4.evaluation.phase2`. It writes only synthetic examples under outputs/phase2/demo and the demo measurements in reports.
