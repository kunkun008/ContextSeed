# ContextSeed

**A personal context system you own across models, apps, devices and time.**

Help tomorrow’s AI understand your past, and your future self see how you became who you are today.

[中文](README.md) · [Setup](SETUP.md) · [Command guide](GUIDE.md) · [Checks](TESTING.md) · [Changelog](CHANGELOG.md) · [Download RC6](https://github.com/kunkun008/ContextSeed/releases/download/v2.1.0-rc.6/agent-work-v2.1.0-rc.6.zip)

Formerly agent-work. RC5 and RC6 archives retain their original names. Extract them separately. Older tools do not recognize the new repository name. Never connect personal data to this public repository.

ContextSeed gives you and your assistants a shared record of decisions, evidence and progress in a local folder. It uses Markdown task cards, indexes and Python tools. Point a new assistant with file and command access at that folder. You can speak naturally while the assistant looks up and maintains the relevant records.

**The scope of the core is settled.** v2.1.0-rc.6 is a release candidate. Core work will focus on fixes, compatibility and reliability. Most new capabilities will ship as separate, optional plugins. Local use needs Python 3.11+ and its standard library. No plugin, database, Git or background service is required. MIT licensed.

## Why start with tasks?

In March you write a voice-over to explain the final farewell in a radio play. At an April reading, the audience understands the scene before the narration starts. You cut the voice-over and keep only the radio. Later you say, “Maybe we could try narration again,” and move on.

Ask a new assistant how the scene ends. **The last thing you said may not be the last decision you made.** A useful record makes three distinctions.

- **Decision.** Keep the radio alone. Narration is an option to revisit. Leave the script alone for now.
- **Evidence.** The audience already understood. Follow the references to the reading notes and script for details.
- **Unknown.** Silence could mean you are still thinking or have dropped the idea. An assistant can ask when it matters.

Keep the script in your writing app and maintain progress in one place. When you switch models, apps or collaborators, you can inspect the record behind an answer and correct a misunderstanding.

## What will still matter in a year?

You may come back with a different question. “When did I start trusting silence more than explanation?”

The answer might span several readings and rewrites. **A task card tells you where the work stands. A long-term knowledge library lets you trace your thinking back to its sources.** Read it yourself, add missing context and correct it. One artistic choice belongs to one story. Date an assistant’s observations and keep the evidence so a new assistant can form its own impression before consulting older assessments.

![Illustrative links between a final scene, reading notes, character motivation and sound design](docs/images/obsidian.png)

*Illustration of fictional notes in an Obsidian workflow, not an app screenshot. The optional `tools/context.py` already supports authorized candidate extraction from cards, user-confirmed knowledge, project and date queries, and Markdown output. Obsidian’s [graph view](https://help.obsidian.md/plugins/graph) displays note links. The links here were chosen by hand.*

Models and apps change. A future model will struggle to reconstruct a turning point you never recorded. Even with unlimited context, sources and withdrawals matter. With limited context, an index and a brief give an assistant a starting point before it consults the originals.

## Beyond the core

These are **plugin plans and prototypes**. RC6 works independently and includes neither a plugin marketplace nor the full integrations below.

### See the work

![Pixel office prototype with four roles working, two waiting and one awaiting handoff](docs/images/office.png)

*Task Factory, a still rendered from the current Pixel Agents–style prototype using fictional data. Positions reflect task records. They cannot establish live activity or presence. RC6 does not include the dashboard.*

The proposed read-only dashboard lets you select a character to see who owes a response, what needs your decision and when progress was last documented. Close the dashboard and the same workflow continues.

### Make records easier to find and trust

- **Sources and search.** Import selected exports from different apps, preserve references and combine keyword and semantic search. Treat permission to store, read and act separately.
- **Incremental review.** An independent assistant could check authorized changes for missing decisions, contradictions, expired facts and stale tasks. Attach evidence and group only consequential uncertainties for review. Archiving retains history.
- **Learning and growth.** Compare work across time, explain observations and invite corrections. Preserve changing views and preferences without letting an old assessment limit future expectations.

### Rediscover an idea when the time is right

You can already record a condition for revisiting an idea. With optional feeds, a new offline captioning tool could bring back a short film you once put aside. You might also opt into periodic reflection on forgotten ambitions. A reminder leaves the choice to restart with you.

One day a phone or smart glasses might quietly surface something you said two years ago. Finish speaking in your own words first. Then compare the two answers and consider what changed your mind. **The records you keep today should help a future assistant understand you and help you see those changes yourself.**

## First trial

Download the RC6 ZIP from Releases, extract it into a separate folder, then open that folder in an assistant with local file and Python access. Ask it to read AGENTS.md and SETUP.md, use local shared mode, clean only unchanged samples and save an idea without starting work. Reopen the same folder in a new conversation and ask what is on hold. Never push personal data back to this template. Back up the entire folder before upgrading.

Use `python3 tools/tm.py check --review` to flag waiting or related tasks for human review. Optional monthly estimates use UTC+8. Short Gemini instructions are opt-in. No dashboard or background monitoring is bundled.


## Check the demo in a separate fresh copy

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
