# agent-work

**Task cards for AI agents. Switch to another AI, another computer, or come back days later, and pick up where you left off.**

[中文](README.md)

Each piece of work is one Markdown card. All reads and writes go through one stdlib-only Python script, `tools/tm.py`. A new agent runs `brief <ID>` and sees the goal, current state, next step and constraints.

- Plain text, works with Claude Code, Codex, Gemini CLI or any agent that can run commands.
- Python 3.9+ only; Git is needed only for syncing between machines.
- Progress and user decisions are append-only with time and signature; one owner per card; credentials are never stored.
- `claim` takes a card over directly, no hand-off needed.

## Quickstart

```bash
python3 tools/tm.py setup --lang en --yes        # defaults; drop --yes to be asked. Or ask your AI: "set up agent-work" (SETUP.md)
python3 tools/tm.py new --domain misc --slug hello --title "First task" --owner alice-bot
ID=misc-$(date +%Y%m%d)-hello
python3 tools/tm.py write $ID progress --as alice-bot --evidence "ran the script" --verification 已验证 "first step done"
python3 tools/tm.py brief $ID                    # what the next agent reads first
python3 tools/tm.py claim $ID --as bob-bot       # another agent takes over directly
```

Eight daily commands: `new` `write` `status` `find` `brief` `claim` `flag` `archive`; see `python3 tools/tm.py -h`.

Section and field names are Chinese on purpose: they are part of the frozen v1 card format. English aliases work on the command line (`state`, `next`, `handover`, `progress`, `decision`, `excluded`, `goal`; statuses `active`, `waiting`, `ready`). With `setup --lang en`, agents write card content in English.

The rest of the documentation is in Chinese: [SETUP.md](SETUP.md), [schema](rules/schema-v1.md), [command reference](tools/tm.py速查手册.md). Browse the sample [index](INDEX.md), [roles](agents/) and [tasks](memory/misc/). Setup preserves these examples.

MIT licensed.
