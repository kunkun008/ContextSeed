# External Raw-Archive Adapters (`adapters/`)

ContextSeed keeps the core workspace decoupled from any specific AI client. Raw conversation logs stay under local `raw/` (ignored by `.gitignore` by default) in a unified, append-friendly JSONL format so `tools/tm.py trace` can read provenance across tools without locking you into one vendor.

## Unified JSONL Schema (9 fields)

Each line in `raw/<source>/<YYYY-MM>.jsonl` is a JSON object with:

- `id`: stable message ID within the source
- `source`: client identifier (e.g. `openmausbot`)
- `thread_id`: thread or session identifier
- `thread_title`: human-readable thread title
- `ts`: ISO-8601 timestamp
- `role`: `user` or `assistant`
- `speaker`: sender label
- `text`: message body (already filtered for private/secret content)
- `private`: boolean (always `false` in exported lines; private/secret lines are dropped before writing)

## Included Adapters

- `export_openmausbot.py`: Read-only adapter for OpenMausBot exported thread directories or JSON files. Supports `--dry-run`, `--exclude`, secret/private filtering, and incremental cursor tracking (`raw/cursors.json`).

Adapters for other AI clients (Claude Code, Codex, Cursor, Gemini, ChatGPT exports) are intentionally left out until verified against each client's real export format.
