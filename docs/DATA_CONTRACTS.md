# Data contracts

Planned contracts. Implementation and migration coverage are tracked in the backlog.

| Record | Fields and constraints |
|---|---|
| Document | `document_id` stable content hash, `filename` safe display name, `media_type` supported MIME, `byte_count` positive integer |
| Segment | `document_id`, `text` nonempty, and one-based `page` for PDF or `line_start` / `line_end` for text |
| Chunk | `chunk_id` namespaced by document ID and chunk configuration, `ordinal` nonnegative, locator and text |
| Hit | Chunk ID and locator, ranking score, rank starting at one, and retrieval mode |
| Citation | Chunk ID, source display name, locator, and excerpt |
| Answer | Status `answered` or `insufficient_evidence`, answer text, unique validated citations and timings in milliseconds |

ChromaDB stores text, embeddings and scalar locator metadata keyed by chunk ID. The index metadata records the embedding model and chunk configuration. Changes that alter vector dimensions or chunk IDs create a separate collection that can be rebuilt from sources. Character offsets, if introduced, refer to normalized text. Markdown is indexed as text and never rendered as trusted HTML.
