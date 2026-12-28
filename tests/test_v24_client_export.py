"""Every client's own history: only what the person typed there counts as their words."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(Path(__file__).resolve().parent), str(BASE / "adapters"), str(BASE / "tools")]
from test_v22_setup_and_raw import WorkspaceTest  # noqa: E402
import export_clients  # noqa: E402
import raw_feed  # noqa: E402

AT, AT_MS = "2026-12-20T02:00:00.000Z", 1797732000000


def lines(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def database(path, schema, **tables):
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript(schema)
        for name, rows in tables.items():
            for row in rows:
                db.execute(f"insert into {name} values ({','.join('?' * len(row))})", row)
    db.close()


def who(home, app):
    """{what was said: who} for the user-role lines of every chat."""
    return {text: speaker for item in export_clients.SESSIONS[app](home)
            for _, _, speaker, text in item["read"]()["messages"] if speaker != "assistant" and text}


class Readers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_claude(self):
        def line(text, entry="cli", **more):
            return {"type": "user", "uuid": text, "timestamp": AT, "entrypoint": entry, "cwd": "/p",
                    "message": {"content": text}} | more
        lines(self.home / "projects/p/s.jsonl",
              line("typed", promptSource="typed"), line("scripted", "sdk-cli", promptSource="sdk"),
              line("old", None), line("meta", promptSource="typed", isMeta=True), line("<command-name>/x</command-name>"))
        self.assertEqual(who(self.home, "claude"), {"typed": "user", "scripted": "program", "old": "unknown"})

    def test_codex(self):
        def rollout(number, originator, text, source="cli"):
            ident = f"00000000-0000-0000-0000-{number:012d}"
            lines(self.home / f"sessions/2026/12/20/rollout-2026-12-20T10-00-00-{ident}.jsonl",
                  {"type": "session_meta", "payload": {"originator": originator, "source": source, "cwd": "/p"}},
                  {"type": "event_msg", "timestamp": AT, "payload": {"type": "user_message", "message": text}})
        rollout(1, "codex-tui", "typed")
        rollout(2, "codex_exec", "scripted")
        rollout(3, "codex-tui", "helper", {"subagent": {}})
        self.assertEqual(who(self.home, "codex"), {"typed": "user", "scripted": "program", "helper": "program"})

    def test_agy_counts_only_what_its_input_history_holds(self):
        lines(self.home / "history.jsonl", {"conversationId": "c1", "display": "typed", "timestamp": AT_MS})
        for ident, text in (("c1", "typed"), ("c2", "scripted")):
            lines(self.home / f"brain/{ident}/.system_generated/logs/transcript.jsonl",
                  {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": AT,
                   "content": f"<USER_REQUEST>\n{text}\n</USER_REQUEST>"})
        # A chat that never appears in the input history is not even opened.
        self.assertEqual(who(self.home, "agy"), {"typed": "user"})

    def test_opencode(self):
        database(self.home / "opencode.db",
                 "create table session_v2(id, directory, title, time_updated, parent_id);"
                 "create table session_message(id, session_id, type, time_created, data, seq);",
                 session_v2=[("s", "/p", "t", AT_MS, None)],
                 session_message=[("a", "s", "user", AT_MS, json.dumps({"text": "typed", "agents": []}), 1),
                                  ("b", "s", "user", AT_MS, json.dumps({"text": "scripted"}), 2)])
        self.assertEqual(who(self.home, "opencode"), {"typed": "user", "scripted": "program"})

    def test_mira(self):
        def chat(ident, *turns):
            folder = self.home / "sessions/claude" / ident
            lines(folder / "turns.jsonl", *({"taskId": text, "startedAt": at, "prompt": text, "text": "ok"}
                                            for text, at in turns))
            (folder / "record.json").write_text('{"workdir": "/p"}', encoding="utf-8")
        chat("typed", ("typed", AT_MS))
        chat("command", ("scripted", AT_MS))
        chat("child", ("child", AT_MS))
        chat("taken", ("first", AT_MS), ("then typed", AT_MS + 1000))
        chat("timed", ("on schedule", AT_MS + 20), ("after it", AT_MS + 900_000))
        (self.home / "spawned-sessions.json").write_text(json.dumps({"sessions": {
            "claude:command": {"command": True, "lifted": True}, "claude:child": {"from": "claude:x"},
            "claude:taken": {"from": "claude:x", "lifted": True}}}), encoding="utf-8")
        lines(self.home / "schedules/runs.jsonl", {"sessionKey": "claude:timed", "at": AT_MS, "status": "ok"})
        self.assertEqual(who(self.home, "mira"), {
            "typed": "user", "scripted": "program", "child": "program", "first": "program", "then typed": "user",
            "on schedule": "program", "after it": "user"})

    def test_alma(self):
        def message(key, thread, text, **marks):
            body = json.dumps({"role": "user", "parts": [{"type": "text", "text": text}]})
            return key, thread, body, AT, json.dumps(marks), None, key, 0
        database(self.home / "chat_threads.db",
                 "create table chat_threads(id, title, metadata, workspace_id, parent_thread_id, is_incognito);"
                 "create table chat_messages(id, thread_id, message, timestamp, metadata, parent_tool_call_id,"
                 " created_at, depth);"
                 "create table workspaces(id, path);",
                 chat_threads=[("t", "t", "{}", None, None, 0), ("cron", "c", '{"isCron": true}', None, None, 0),
                               ("private", "p", "{}", None, None, 1), ("child", "c", "{}", None, "t", 0)],
                 chat_messages=[message("1", "t", "typed", source="app"), message("2", "t", "cron", source="cron"),
                                message("3", "t", "sent", source="app", fromThreadId="x"),
                                message("4", "t", "from chat app", source="telegram-group"),
                                message("5", "t", "unmarked"), message("6", "cron", "in cron", source="app"),
                                message("7", "private", "incognito", source="app"),
                                message("8", "child", "in child", source="app")])
        self.assertEqual(who(self.home, "alma"), {"typed": "user", "cron": "program", "sent": "program",
                                                  "from chat app": "channel", "unmarked": "unknown"})


class Command(WorkspaceTest):
    def test_one_run_stores_typed_lines_once_and_leaves_scripts_out(self):
        home = self.root / "claude-home"
        for name, entry, how in (("chat", "cli", "typed"), ("script", "sdk-cli", "sdk")):
            lines(home / f"projects/p/{name}.jsonl", {"type": "user", "uuid": name, "timestamp": AT, "cwd": str(self.root),
                                                      "entrypoint": entry, "promptSource": how,
                                                      "message": {"content": f"记一下 {name}"}})
        self.setup_cli("--knowledge", "extended", "--raw", "on", "--entry-scope", "local", "--files", "together")
        self.setup_cli("--raw-auto", "claude", "--raw-include", str(self.root), "--raw-home", str(home),
                       "--raw-since", "2026-12-20")
        for expected in ("新增 1 条", "新增 0 条"):
            out = self.run_cli("adapters/export_clients.py", "--app", "claude", "--configured",
                               "--out-root", str(self.root / "raw")).stdout
            self.assertIn(expected, out)
        stored = [json.loads(line) for line in (self.root / "raw/claude/2026-12.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(row["speaker"], row["text"]) for row in stored], [("user", "记一下 chat")])

    def test_every_client_has_a_reader_a_name_and_a_data_folder(self):
        self.assertEqual(set(raw_feed.CLIENTS), set(export_clients.SESSIONS))
        self.assertEqual(set(raw_feed.CLIENTS), set(export_clients.NAMES))
        for app in raw_feed.CLIENTS:
            self.assertTrue(raw_feed.data_home(app, {"HOME": "/h"}).is_absolute())
