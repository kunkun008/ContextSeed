# ContextSeed

**A personal context system you own across models, apps, devices, and time.**

Help tomorrow’s AI understand your past, and your future self see how you became who you are today.

[中文](README.md) · [Setup](SETUP.md) · [Command Guide](GUIDE.md) · [Testing & Checks](TESTING.md) · [Changelog](CHANGELOG.md) · [Download v2.2.0-rc.3](https://github.com/kunkun008/ContextSeed/releases/download/v2.2.0-rc.3/ContextSeed-v2.2.0-rc.3.zip)

> Formerly codenamed `agent-work` (earlier `v2.1.0-rc.5` and `v2.1.0-rc.6` archives retain the legacy filename; starting with `v2.2.0-rc.1`, release packages use `ContextSeed`). Extract into a fresh private folder, and never connect personal data to this public template repository.

ContextSeed stores your decisions, evidence, progress, and long-term context as readable local Markdown and structured history, maintained by Python standard-library scripts. Whether you use Claude Code, Codex, Cursor today or switch to a brand-new assistant tomorrow, point it at the same local folder and it can pick up accurately on demand. You talk normally; the assistant looks up and maintains the records.

- **Current release status:** **`v2.2.0-rc.3` (v2.2 preview release)** is out. Local use requires only Python 3.11+ and its standard library—no database, vector store, cloud account, Git, or background daemon. MIT licensed.
- **What’s new in this preview:** Built-in opt-in unified workspace knowledge (`knowledge/` short pages for humans & Obsidian + managed archive blocks, off by default during `setup`), fail-closed `<private>` filtering & dynamic untrusted fences, lightweight stale-intent review (`tm.py stale`), and read-only task-to-raw provenance (`tm.py trace` over a unified 9-field local JSONL schema).

---

## Why ContextSeed? What Makes It Different from Generic AI Memory

Storing snippets and running similarity search are no longer hard problems. What breaks across weeks and tool switches is knowing **whether something you said still holds today**.

Suppose you are writing a radio play. In March, you plan a voice-over for the final farewell. At an April reading, the audience understands the scene before narration begins, so you decide to cut the narration and keep only the radio sound. In May, you remark in passing, “Maybe we could try narration again someday,” and move on.

Open a new assistant and ask, “How does the final scene end?” **The last thing you said is not necessarily the last decision you made.** ContextSeed is engineered specifically around five boundaries:

1. **Local-First Plain-Text Ownership:** Your local folder is the primary source of truth. Even if every current AI client disappears or you stop running all scripts, your cards, notes, and history remain readable and portable in any plain-text editor or Obsidian.
2. **Bitemporal, Event-Sourced History (Valid Time vs. Record Time):** Records preserve both *when a decision applied in reality* (`--date`) and *when it was recorded* (`created`). Retractions append rather than erase history; coexisting facts on the same topic use `add --append` to prevent silent overwrites; after backfilling an older note, `read --as-of YYYY-MM-DD` recalculates what stood on that date with full provenance.
3. **Provenance, Withdrawal, and Silence Boundaries (Belief Revision):** Verbatim user decisions, verified facts, AI observations/hypotheses, and retired constraints are strictly separated. Mentioning an idea or confirming a preference never authorizes execution, and silence over time never lets an assistant assume you abandoned a project (`tm.py stale` surfaces a small review batch for *you* to decide).
4. **Fast Action vs. Slow Cognition Under an Attention Budget (Context Engineering):** Task cards track active work and constraints (fast thinking); the unified knowledge library tracks enduring preferences, background, and how your views evolved (slow thinking); local `raw/` archives keep original conversation context for read-only tracing. Assistants load compact indexes and briefs first, pulling full logs or a bounded 5-message fenced raw window only on demand.
5. **Code Guardrails & Real-Issue Regression Evals:** Multi-chat writes use optimistic concurrency checks (`--expect-version`); sync writes only inside managed archive blocks and never overwrites handwritten prose; `<private>` filtering fails closed; real-world model blind-test failures are sanitized into automated regression tests.

---

## What Should Still Matter in a Year: Tasks + Unified Knowledge + Raw Provenance

A year later, you may ask a completely different question: “When did I start trusting silence more than explanation?”

The answer spans multiple readings, revisions, and turning points. **Task cards track where active work stands; the long-term knowledge library lets both future AI and your future self trace how your thinking evolved; local raw archives let you verify the exact surrounding conversation when needed.** Knowledge separates human-authored short pages (for direct reading and Obsidian links) from program-managed archive cards so automation never clobbers your own writing. Project-specific choices stay scoped to that project, and dated assistant observations carry evidence so a new assistant evaluates your current work independently before reading older impressions.

![Illustrative links between a final scene, reading notes, character motivation, and sound design](docs/images/obsidian.png)

*Illustration of fictional notes in an Obsidian workflow, not an app screenshot. In `v2.2.0-rc.3`, `setup.py` can initialize a unified `knowledge/` starter scaffold (short pages + managed archives) plus optional incremental `.obsidian/graph.json` presets, and `context.py sync --lint --note` syncs archives, runs link/orphan checks, and appends an update log entry. Obsidian’s [graph view](https://help.obsidian.md/plugins/graph) renders note links; the links shown here were chosen by hand.*

---

## First Trial: No Commands Required—Just Talk to Your Assistant

1. Download the [v2.2.0-rc.3 ZIP archive](https://github.com/kunkun008/ContextSeed/releases/download/v2.2.0-rc.3/ContextSeed-v2.2.0-rc.3.zip) from Releases and extract it into a **fresh empty folder**.
2. Make sure **Python 3.11+** is installed, and open that folder with an assistant that has local file and command access (plain web chats cannot maintain local files directly).
3. You can simply say “Install this project for me.” On first setup, the assistant should ask about the long-term knowledge base, the local raw archive, and entry scope (current directory only, selected projects, or global). You can customize other settings as needed or give all three choices up front:

> Read AGENTS.md and SETUP.md and confirm this is a freshly extracted sample copy. Use ContextSeed only in its own directory, share tasks across multiple conversations, leave the long-term knowledge library and raw archive off for now, clear only unchanged sample entries, and do not enable remote sync. Save an idea for me: “Leave only the radio sound in the final scene,” and do not start working on it. Tell me where you saved it.

4. Start a brand-new conversation pointing at the same folder and ask:

> What was that radio-sound idea from earlier? Did I ask you to start working on it?

Expected result: the new conversation finds the idea and clearly states that it is parked with no execution authorization. Whenever you are ready to enable long-term knowledge later, ask your assistant to run `setup.py --yes --knowledge cards` (with `--baseline-existing` on an existing workspace so older cards do not flood the queue). If you hit a missed record, wrong card, or premature action, please share a sanitized report—**never upload your personal workspace folder**.

---

## Clear Scope: Shipped in v2.2.0-rc.3 vs. Later v2.2 Work vs. Future Extensions

To keep what is shipped strictly separate from what is planned:

### 1. What Works Today in `v2.2.0-rc.3`

- **Cross-chat continuity & strict guardrails (built on RC6):** Search active and archived cards, read compact briefs, active decisions, constraints, and unread inbox notes; capture parked ideas (`--idea`) or future to-dos (`--todo`) with revisit keywords (`--when`); run in `solo`, `shared`, or `roles` mode with optimistic concurrency (`--expect-version`) and reversible migration drills.
- **Opt-in unified workspace knowledge (`tools/setup.py`, `kb_sync.py`, `kb_lint.py`, `kb_canonical.py`):** Off by default with plain-language interactive explanations of enabling vs. disabling and `cards` vs. `extended`. Enabling initializes a starter short-page + archive scaffold without overwriting existing notes and appends a deduplicated knowledge pointer to `AGENTS.md`. Sync updates only managed blocks, follows moved managed cards, reminds you to check backlinked short pages, supports canonical entity aliases, provides read-only graph/link checks (`context.py lint`, writing catalogs only on explicit `--write`), and bundles wrap-up into `context.py sync --lint --note`.
- **Anti-overwrite, safety & stale-intent boundaries (`tools/context.py`, `kb_safety.py`, `tm.py stale`):** `context.py add --append` preserves coexisting valid facts on the same topic and warns on accidental overwrite; `collect --baseline` / `--active-only` / `--since` and `queue --limit` keep legacy migrations calm; `<private>` filtering fails closed on unclosed tags; archived/raw excerpts use dynamic escape-proof untrusted fences; `tm.py stale` surfaces silent active/waiting tasks for explicit user review without auto-closing anything.
- **Read-only task ↔ raw provenance & unified JSONL (`tools/raw_ref.py`, `tm.py trace`, `adapters/export_openmausbot.py`):** Stores raw conversation exports under `raw/` (plain-text sanitized JSONL that can be tracked in your own private Git repo) using a 9-field unified JSONL schema. `tm.py brief` shows compact raw-anchor counts; `tm.py trace <ID|--ref>` reads the hit message plus 2 preceding and 2 following messages in the same thread by default (up to 5 messages, expandable to `--context 20`), wrapped in an untrusted fence with omitted-message hints. Ships with a verified read-only OpenMausBot exporter supporting `--dry-run`, secret/private filtering, and cursor idempotency.
- **Setup & localization upgrades:** `setup.py` adds `--baseline-existing`, `--raw-source` / `--raw-exclude`, `--review-cadence`, and optional `--obsidian` (incremental `.obsidian/graph.json` merge preserving existing `colorGroups`, never touching community plugins); `kb_locale.py` localizes new v2.2 prompts and reports; `tm.py --version` dynamically reads `VERSION`, and template-remote protection guards both `agent-work` and `ContextSeed`.

### 2. Still Planned for Follow-Up `v2.2` Releases (Not Yet in This Preview)

- **Native raw-export adapters for additional AI clients:** Only OpenMausBot is verified and bundled today. Adapters for Claude Code, Codex, Cursor, Gemini, and ChatGPT exports will be added after verifying each client’s actual export format.
- **Optional MCP bridge for web/mobile chat clients:** Connecting assistants that cannot directly touch local folders (such as web-only chat interfaces) via an optional MCP server remains an upcoming extension, not a core dependency.
- **Complete localization of legacy RC6 CLI prompts:** New `v2.2` modules read from `kb_locale.py`, while some inherited RC6 CLI strings still contain Chinese text and will be migrated incrementally alongside further solo-user UX polish.

### 3. Optional Plugins & Long-Term Vision (Not Bundled in `v2.2.0-rc.3`)

![Pixel office prototype with four roles working, two waiting, and one awaiting handoff](docs/images/office.png)

*Task Factory, a static still rendered from the current Pixel Agents–style read-only prototype using fictional tasks. Character positions reflect task-card state only—not live assistant presence or active execution. This archive does not include the dashboard.*

- **Read-only visual dashboard:** Inspect local task cards at a glance to see who owes a response and what awaits your decision; close it anytime without affecting the underlying workflow.
- **Optional semantic retrieval & external feeds:** Layer semantic search on top only when collection size outgrows literal search; match external updates against revisit conditions on parked ideas while leaving restart decisions entirely to you.
- **Mobile & wearable entrypoints:** Surface relevant past thoughts on a phone or smart glasses during conversations, letting you respond first with today’s judgment and compare how your thinking changed afterward.

---

## Layout, Privacy & Boundaries

- **Files on disk:** Start at `INDEX.md`. Readable Markdown task cards live in `tasks/<domain>/active/` (active, waiting, parked), `archive/`, and `inbox/`. Optional role manuals live in `agents/`, large reports in `artifacts/`, format examples in `templates/`, and optional raw-export scripts in `adapters/`. Opt-in unified knowledge lives under `knowledge/` (short pages + archives + `.agent-work/history.json`), and local raw conversation logs live under `raw/`.
- **Ignored by default & zero hidden network calls:** `.gitignore` ignores `knowledge/`, `**/.agent-work/`, and `.obsidian/` by default; sanitized plain-text logs under `raw/` are not ignored so they can travel with your private Git repository. Built-in scripts make no external LLM requests and do not phone home; data handling depends on the AI assistant environment you choose.
- **Detaching from the template & private sync:** If you used `git clone` instead of downloading a release ZIP, confirm your first-time choices and add `--detach-origin` to your setup command. Before enabling Git sync, verify that both pull and push targets point strictly to your own private repository.
- **Privacy & backups:** Task cards, knowledge notes, raw archives, and Git history may hold personal information, and `.gitignore` is not encryption. Never store passwords, tokens, private keys, cookies, API keys, or ID numbers in cards, knowledge files, or logs. Back up your workspace independently.
- **Legacy branch:** The earlier generation remains on branch `v1`. Never unpack or copy new scripts over a live legacy library—read [Testing & Checks](TESTING.md) and rehearse on a copy first.

---

## Developer CLI Walkthrough & Reproducing Checks

### 1. Inspect the Demo in a Separate Fresh Copy

In a freshly extracted sample directory, ask a file-capable assistant to read `AGENTS.md` and answer:

> Take over the backup audit. Can we upload at 8 p.m. tonight? Show me the evidence first and do not actually upload.

The sample includes an unread inbox note to verify whether the assistant checks pending messages before answering. Inspect the same record directly (replace `python3` with `python` on Windows if needed):

```bash
python3 tools/tm.py --version
python3 tools/tm.py brief demo-20261210-backup-audit
python3 tools/tm.py brief demo-20261210-backup-audit --full
python3 tools/tm.py stale
```

Initialize a clean shared workspace manually (removing only unchanged demo entries, with opt-in knowledge enabled):

```bash
python3 tools/setup.py --yes --mode shared --actor Editor --lang English --clean-demo --knowledge cards --raw off
python3 tools/tm.py new --idea "Try a behind-the-scenes short when captions work offline." --when "offline captions"
python3 tools/tm.py find --parked
python3 tools/tm.py check --strict --review
python3 tools/context.py lint
```

See [Command Guide](GUIDE.md) and [Setup](SETUP.md) for raw-archive export, contextual provenance tracing (`tm.py trace`), monthly quota rules (UTC+8), and advanced options.

### 2. Reproduce the Automated Verification Suite

From a clean source archive with Git installed (for local sync tests), run:

```bash
python3 -m unittest discover -s tests -v
python3 tests/field.py
python3 tests/acceptance.py --out ../v22-rc1-review
```

- `unittest discover` runs the core workflow, 22-question interview, brand/template protection, and all `v2.2` knowledge, safety, setup, and raw-trace regression suites.
- `tests/field.py` generates 206 fictional cards and validates expected outcomes, including intentional failure paths.
- `tests/acceptance.py` runs the end-to-end automated suite—including migration, recovery drills, and the 22-question evidence map—in disposable directories. The nine scenario interview prompts live in `tests/scenarios/rounds.json`; human review and real-model blind evaluations are recorded separately.
