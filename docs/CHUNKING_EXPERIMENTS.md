# Phase 2 | First chunking experiment

Run `python -m project_4.ingestion.chunk_demo` from the project environment.
It validates each record against [the schema](CHUNK_METADATA_SCHEMA.json)
and writes [seven sample records](../data/processed/chunks.sample.jsonl).
Both methods use the same 175-character fictional Persian shop guide.
Keep the sample out of the real search index.

| Version 1 method | Character limit | Chunk lengths | Repeated characters |
|---|---:|---|---:|
| Fixed windows | 80 | 80, 80, 39 | 24 |
| Markdown headings | 80 | 18, 48, 35, 74 | 0 |

Fixed windows advance 68 characters. The last 12 characters of one window
appear at the start of the next. A window can mix security and invoicing.
The second method keeps these topics separate. Long sections split at a
line break, then a space, then the size limit. Each piece keeps its heading
path. A heading alone can make a short chunk with little useful information.

Offsets count characters from zero and exclude the end position. Chunk
numbers restart on each page. The synthetic timestamp is a fixed test value.
The sample tests boundaries and metadata only. Compare retrieval on identical
approved documents and questions before choosing a method.
