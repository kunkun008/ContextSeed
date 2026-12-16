# Agent Working Memory (v2)

Developer preview. Use a private copy with its own remote. Read brief before editing. Pass --expect-version VERSION for summary replacement, close and decision replacement. Add --kind 原话 (quote) or --kind 转述 (paraphrase) and --source SOURCE to decisions. Use --replaces N to supersede an entry, then review the summary. Use brief --full for history and check --kb-root PATH to validate page IDs. See TESTING.md.
[简体中文](README.md)

A lightweight, plain-Markdown, zero-dependency, Git-synced working memory system designed so any AI agent (Claude Code, Gemini CLI, Codex, OpenMausBot, or local models) can pick up your ongoing work without missing user decisions or repeating solved pitfalls.

## 3-Layer Reading Model (Stop as soon as you have enough)

1. **Layer 1 — Index**:
   - `INDEX.md` (repo root): Constant-size global cockpit and domain router (totals, unread inbox alerts, waiting-for-user list, domain links).
   - `tasks/<domain>/INDEX.md`: Focused active task list for one domain; specialist agents only read their own domain index.
   - `tasks/archive/INDEX.md`: Standalone archive index; skipped during daily work (0 tokens), consulted only for historical lookup.
2. **Layer 2 — Handover Brief**:
   - `python3 tools/tm.py brief <id>`: Pins unread cross-role `inbox` notes on top, followed by Summary, current decisions, cautions, and a log line count.
   - `python3 tools/tm.py find <terms>`: Searches header, Summary, User Decisions, Notes/Cautions, and Logs, printing only matched cards plus a single hit-location line.
3. **Layer 3 — Full Card & Artifacts**:
   - `tasks/<domain>/<id>.md` for complete history, plus `artifacts/` for large deliverables, screenshots, and raw logs.

## Directory Layout (English Paths + Content in Any Language)

```text
.
├── AGENTS.md                   # Pure runtime rules for working AI (mirrored to CLAUDE.md / GEMINI.md)
├── README.md / README.en.md    # Bilingual human documentation
├── INDEX.md                    # Layer 1 global router index (auto-generated)
├── tasks/
│   ├── <domain>/               # One folder per domain (e.g. net/, life/, work/)
│   │   ├── INDEX.md            # Domain index (auto-generated)
│   │   ├── <id>.md             # Task card: <domain>-<YYYYMMDD>-<slug>.md
│   │   └── inbox/<id>/         # Swarm inbox: isolated notes from non-owners (zero conflicts)
│   └── archive/                # Archived cards (grouped by year)
│       ├── INDEX.md            # Full archive index (auto-generated, skipped in daily work)
│       └── <YYYY>/
├── roles/                      # Long-term specialist role descriptions (e.g. roles/netadmin.md)
├── templates/                  # Structural reference templates (role.md, task.md; kept permanently)
├── artifacts/                  # Large outputs/screenshots/logs (gitignored)
└── tools/
    ├── setup.py                # Initial setup (any language), first-card demo cleanup & role compiler
    └── tm.py                   # 7 daily commands (new/brief/find/write/note/close/sync) + check
```

## Quick Start

1. **Initialize language and confirm your Git destination (so private tasks are never pushed to a public template remote)**:
   Supports ANY language your LLM speaks (e.g. `English`, `简体中文`, `日本語`, `Español`).
   - **Local-only mode** (detach the inherited template `origin`):
     ```bash
     python3 tools/setup.py --yes --detach-origin --lang "English" --actor "my-ai" \
       --first-domain misc --first-slug first-task --first-title "Set up my workspace" --first-light
     ```
   - **Multi-device Git sync** (point `origin` to your own private repository):
     ```bash
     python3 tools/setup.py --yes --remote <your-private-repo-url> --lang "English" --actor "my-ai" \
       --first-domain misc --first-slug first-task --first-title "Set up my workspace" --first-light
     ```
   Or run `python3 tools/setup.py` interactively. Creating your first real card automatically removes the built-in demo cards (any real cards you create, demo cards with new notes, and `templates/` are always preserved). Always verify `git remote -v` before your first `tm.py sync` push.

2. **Compile a specialist workspace entry (optional, for separate AI folders)**:
   ```bash
   python3 tools/setup.py --role netadmin --out /path/to/netadmin-workspace --all-clients
   ```
   Combines root `AGENTS.md` + `roles/netadmin.md` into the target workspace without touching the shared repository root. If multiple bots share one folder in OpenMausBot, put each role's content into its own `SOUL.md`.

3. **Commands & Environment Notes**:
   - Run `python3 tools/tm.py -h` or `python3 tools/tm.py <cmd> -h` for help. Use `python3` by default; if `python3` is unavailable (e.g. on some Windows setups), fall back to `python` or `py`. Prefer `--file <utf8.txt>` for multiline text.
   - **Auto-push & Read-only Handover**: When a Git remote is configured, write commands (`new`/`write`/`note`/`close`) auto-push after committing; if pushing fails, the local commit is preserved with a clear notice (never force-pushed). If `sync` fails, you can still do read-only handover (`INDEX.md`, `brief`, `find`) while keeping in mind local copies may be stale and watching for conflicts before writing.
   - **Ownership Scope Note**: Owner checks only guard against accidental edits, not impersonation.
   - **Codex `workspace-write` Sandbox Note**: Codex's `workspace-write` sandbox mounts `.git` read-only (and disables network access by default), so `tm.py` cannot auto-commit inside it—files are still saved to disk, uncommitted paths are listed and recorded in `.tm-pending.json`, and the next write or `tm.py sync` with `.git` writable will automatically commit them. Recommended: keep `workspace-write` and run `python3 tools/tm.py sync` from a terminal outside the sandbox to commit and push. Fine-grained `.git`-only write allowance without disabling the sandbox (varies by Codex version): **TBD / unverified**.

## Planned and optional External Plugins (Zero Core Coupling)

- **Knowledge Base**: Separate repo (e.g. Obsidian); link via `kb:` and mark `settle: pending`.
- **Dashboard**: Read-only parser over `INDEX.md` and `tasks/*/*.md`.
- **Semantic Search**: Stable `id`, `domain`, `tags`, and fixed `##` headings are reserved; `.tm-index/` and `*.db` are already gitignored.
- **Transcript Archive**: Independent chat exporters archive raw logs elsewhere; look up by verbatim quote + date without adding back-pointers to task cards.
