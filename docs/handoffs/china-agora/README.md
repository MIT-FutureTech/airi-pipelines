# China AGORA corpus handoff

Two LawAI Gov Hub batches of Chinese AI governance documents for machine prescreening. All record IDs use `lawai-govhub-cn/cn:<16 lowercase hex characters>`, exactly `<source_dataset>/<source_id>`.

| Archive | Import instructions |
| --- | --- |
| [Batch 01](china-agora-batch-01-clean.zip) | Load `corpus.jsonl` (159 inputs). The status list and bilingual title register account for all 190 records, including 31 held for follow-up. |
| [Batch 02](china-agora-batch-02-expanded.zip) | Load `corpus.jsonl` (109 inputs). If the 100-record version is already imported, load only `additions-only.jsonl` (9 inputs). |

For earlier imports that used the old ID format, apply `id-crosswalk.jsonl` before loading replacements. The ZIPs include SHA-256 manifests and schema coverage reports. These are prescreen inputs, not final AGORA classifications or conclusions about current legal force. The bilingual PDF is a document register, not an English translation of the full texts.
