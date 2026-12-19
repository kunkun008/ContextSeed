# agent-work

**Keep the experience you build with AI. Pick up a task with a different assistant, and look back later to see how your thinking changed.**

[中文](README.md) · [Setup](SETUP.md) · [Command guide](GUIDE.md) · [Checks](TESTING.md) · [Changelog](CHANGELOG.md)

**v2.1.0-rc.6 · Release candidate** · Synthetic examples · Python 3.11+ · Standard library · MIT. Local use requires no Git, database, or account with a particular model provider.

## Why this exists

Imagine working with an assistant on a screenplay for months. It knows why episode eight is on hold and which endings you have tried. Switch tools and you have to tell the story again. Even a complete transcript leaves a new collaborator with a difficult question. Which of your earlier decisions still apply?

Our goal is to keep personal context with its owner across models, programs, and devices. Task cards answer what is happening now, what can happen next, and what must wait. A separate knowledge collection lets you and future assistants look back at what you thought, the evidence you had, and how things changed.

A writer should be able to speak naturally and leave the filing to an assistant. When context is limited, a short briefing gets you started. Even if a model can eventually read everything at once, your history will still be worth keeping.

Imagine a phone or a pair of glasses quietly showing something you said on this topic two years ago. You can answer in your own words today and compare the two views afterward. **Earlier thoughts are a reference. You decide what you believe now.** The local text workflow lets you rehearse this example. Live listening, wearable hardware, and real-time notifications are outside this build.

## Try it

Unzip into a fresh private directory. Ask a file-capable assistant to read `AGENTS.md` there and tell you whether the backup rehearsal can upload at 8 p.m. Ask it to check the evidence and take no external action. There is a pending message to find. To inspect it yourself, run the following commands from the directory. On Windows use `python` if needed.

    python3 tools/tm.py --version
    python3 tools/tm.py brief demo-20261210-backup-audit
    python3 tools/tm.py brief demo-20261210-backup-audit --full

When ready, use a new copy. The example below clears pristine demo data, sets English as the working language, and creates an idea shared by your conversations. It remains parked until you decide to start.

    python3 tools/setup.py --yes --mode shared --actor Editor --lang English --clean-demo
    python3 tools/tm.py new --idea "Try a behind-the-scenes short when captions work offline." --when "offline captions"
    python3 tools/tm.py find --parked
    python3 tools/tm.py check --strict

## What works here

- Look up active and archived work, inspect recent decisions, retract an outdated constraint, and retain the original record. A stale update must be reconciled.
- Save a single sentence and keep its ID when work begins. Repeated mentions can raise its review priority. Keep the professional source files in place and track progress once.
- Use one assistant (`solo`), share tasks across chats (`shared`), or set stable owners (`roles`). Verified facts, user-authorized changes, and suggestions have separate paths.
- Opt in to incremental collection from cards (`cards`) and use `collect --feed FILE --once SOURCE` for an authorized one-time import. Use `extended` only for ongoing permission to supply excerpts. Review candidates before accepting them. See current confirmed statements by topic. Backfill earlier statements with `--date` and use `read --as-of YYYY-MM-DD` to inspect a past view. Same-day decisions follow entry order. After a backfill, repeat past lookups to include the newly supplied evidence. Look up current topic names with `read --topics --scope PROJECT`. Request history separately. Assess new work independently before considering earlier observations.
- Rehearse a migration on sanitized copies. Keep the working library intact while reviewing every old card, archive, attachment, and loose item. Check changes and practice recovery before switching.

## Files and privacy

Start at `INDEX.md`. Readable Markdown lives in `tasks/<domain>/active/`, `archive/` and `inbox/`. Optional role instructions live in `agents/`. See `templates/` and `artifacts/` for formats and large outputs. Knowledge collection is off by default. Its local JSON history lives in `knowledge/.agent-work/history.json` or a separate directory of your choice. `python3 tools/context.py read --history` renders confirmed history in Markdown.

If you cloned a template, detach its remote first with `python3 tools/setup.py --yes --detach-origin` in the fresh clone. Verify your own private pull and push targets before enabling sync. Writes can push automatically. Back up ignored data, settings, artifacts, and snapshots separately. Git ignore rules and topic filters provide no access control or encryption. The assistant you choose has its own data handling policies.

The scripts make no model API calls. An assistant interprets meaning and verifies permissions and sources. Opportunity lookup uses keywords and a small set of phrase rules and cannot activate a task. Semantic search, feeds, scheduled reminders, app-specific transcript importers and device integrations are optional future work. You can try the core independently. See `v1` for the earlier branch. Never install over a live library.

## Reproduce the checks

From a clean source archive with Git available for local sync tests, run `python3 -m unittest discover -s tests -v` and `python3 tests/field.py`. The latter builds 206 fictional cards and checks expected outcomes, including deliberate failures. Human review and a real restore rehearsal are separate. Operational instructions and fixtures use Chinese. The command-line flags are identical across languages.

Run `python3 tests/acceptance.py --out ../rc6-review` to repeat the full automated suite, including migration and recovery, in disposable directories. It writes logs and the 22-question evidence map to a new folder. The nine interview prompts are in `tests/scenarios/rounds.json`. Independent assessment is recorded separately.

### First trial

Download the RC6 ZIP from Releases, extract it into a separate folder, then open that folder in an assistant with local file and Python access. Ask it to read AGENTS.md and SETUP.md, use local shared mode, clean only unchanged samples and save an idea without starting work. Reopen the same folder in a new conversation and ask what is on hold. Never push personal data back to this template. Back up the entire folder before upgrading.

Use `python3 tools/tm.py check --review` to flag waiting or related tasks for human review. Optional monthly estimates use UTC+8. Short Gemini instructions are opt-in. No dashboard or background monitoring is bundled.
