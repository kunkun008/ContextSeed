# External Raw-Archive Adapters (`adapters/`)

ContextSeed keeps the core workspace decoupled from any specific AI client. Cleaned raw conversation logs stay under `raw/` in a unified, append-friendly plain-text JSONL format so `tools/tm.py trace` can read provenance across tools without locking you into one vendor, and they can be tracked in your own private Git repository once credentials and `<private>` content are filtered out.

## Unified JSONL Schema (9 fields)

Each line in `raw/<source>/<YYYY-MM>.jsonl` is a JSON object with:

- `id`: stable message anchor, with a source-specific prefix to avoid collisions
- `topic`: readable topic or thread title
- `text`: message body after privacy and credential filtering
- `scope`: the project or other scope approved for this export
- `date`: message date as `YYYY-MM-DD`
- `speaker`: `user` or `assistant`
- `source_app`: client identifier such as `openmausbot`
- `thread`: stable thread or session identifier
- `ts`: ISO 8601 message timestamp with a time zone

Use only approved user and assistant messages. Filter credentials and excluded content before writing.
Remove `<private>` sections and drop messages with malformed private tags. A dry run can verify the schema,
stable anchors and filtering without writing files. Keep the source history read-only.

## Included Adapters

- `export_openmausbot.py`: Read-only adapter for OpenMausBot exported thread directories or JSON files. Supports `--dry-run`, secret/private filtering, and incremental cursor tracking (`raw/cursors.json`). It uses the exclusions saved by `tools/setup.py --raw-exclude` and `--exclude`.

Adapters for other AI clients (Claude Code, Codex, Cursor, Gemini, ChatGPT exports) are intentionally left out until verified against each client's real export format.
