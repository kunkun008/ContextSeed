# Agent Working Memory (v2)

Developer preview. Use a private copy with its own remote. Read brief before editing. Pass --expect-version VERSION for summary replacement, close and decision replacement. Add --kind 原话 (quote) or --kind 转述 (paraphrase) and --source SOURCE to decisions. Use --replaces N to supersede an entry, then review the summary. Use brief --full for history and check --kb-root PATH to validate page IDs. See TESTING.md.
[简体中文](README.md)

A lightweight, plain-Markdown, zero-dependency, Git-synced working memory system designed so any AI agent (Claude Code, Gemini CLI, Codex, OpenMausBot, or local models) can pick up your ongoing work without missing user decisions or repeating solved pitfalls.

## 3-Layer Reading Model (Stop as soon as you have enough)

1. **Layer 1 — Index**:
   - `INDEX.md` (repo root): Constant-size global cockpit and domain router (totals, unread inbox alerts, waiting-for-user list, domain links).
   - `tasks/<domain>/INDEX.md`: Focused active task list for one domain; specialist agents only read their own domain index.
   - `tasks/ARCHIVE.md`: Standalone archive index; skipped during daily work (0 tokens), consulted only for historical lookup.
2. **Layer 2 — Handover Brief**:
   - `python3 tools/tm.py brief <id>`: Pins unread cross-role `inbox` notes on top, followed by Summary, current decisions, cautions, and a log line count.
   - `python3 tools/tm.py find <terms>`: Searches header, Summary, User Decisions, Notes/Cautions, and Logs, printing only matched cards plus a single hit-location line.
3. **Layer 3 — Full Card & Artifacts**:
   - `tasks/<domain>/active/<id>.md` for complete history, plus `artifacts/` for large deliverables, screenshots, and raw logs.

## Directory Layout (English Paths + Content in Any Language)

```text
.
├── AGENTS.md                   # Pure runtime rules for working AI (mirrored to CLAUDE.md / GEMINI.md)
├── README.md / README.en.md    # Bilingual human documentation
├── INDEX.md                    # Layer 1 global router index (auto-generated)
├── agents/
│   ├── AGENT.template.md
│   └── <role>/AGENT.md
├── tasks/
│   ├── ARCHIVE.md
│   └── <domain>/
│       ├── INDEX.md
│       ├── active/<id>.md
│       ├── archive/<YYYY>/<id>.md
│       └── inbox/<id>/
├── templates/task.md
├── artifacts/README.md         # Local output guide
├── tests/                      # Source only, with isolated fixtures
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
   Writes a short pointer to the shared workspace and role file. Existing files with different content are preserved. Shared clients can point to `agents/<role>/AGENT.md`.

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

Tasks stay in their domain across handoffs. Legacy cards remain readable. See [local outputs](artifacts/README.md). Only the guide is tracked by default. Use the source tree for automated tests.

## Resuming work

A new model in the same role can resume via brief. Claim an offered task with close --owner and the current version. Waiting status is restored when recorded. For an explicitly authorized reassignment only, use the existing --force override and record the reason. Resolve duplicate IDs before writing. A decision replacement can include both --summary and --next. Otherwise review the pause before continuing. Use close --summary for the outcome and verification. Read full history when assessing legacy decisions or past failures.
