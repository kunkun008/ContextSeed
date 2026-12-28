#!/usr/bin/env python3
"""Store the chats held in coding clients on this device as local, filtered JSONL.

Reads each client's own history files and never writes to them. Only lines the person typed in the client count as
`user`. A chat with none of them, such as a scripted run or an engine driven by another app, is left alone.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import export_openmausbot as shared
import kb_safety
import kb_sync
import raw_feed
import tm

NAMES = {"claude": "Claude Code", "codex": "Codex", "agy": "Antigravity", "opencode": "OpenCode",
         "mira": "Mira", "alma": "Alma"}
# Who a user-role line came from when the person did not type it.
SOURCES = {"program": "程序调用", "channel": "聊天渠道", "unknown": shared.UNKNOWN}

CLAUDE_TYPED_IN = {"cli", "claude-vscode", "claude-desktop"}
CLAUDE_TYPED_AS = {"typed", "queued", "suggestion_accepted"}
CLAUDE_NOISE = ("<command-", "<local-command-", "<bash-", "<task-notification", "[Request interrupted")
CODEX_TYPED_IN = {"codex-tui", "codex_cli_rs", "codex_vscode", "Codex Desktop", "codex_desktop"}
CODEX_REQUEST = "## My request for Codex:"
INJECTED = re.compile(r"\s*<(system-reminder|ide_\w+)>.*?</\1>\s*", re.S)
AGY_REQUEST = re.compile(r"<USER_REQUEST>\n?(.*?)\n?</USER_REQUEST>", re.S)


def json_lines(path):
    """(line number, object). A line still being written is not an object yet and is read next time."""
    with path.open(encoding="utf-8", errors="replace") as stream:
        for number, line in enumerate(stream):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if isinstance(value, dict):
                yield number, value


def stamp_of(path):
    info = path.stat()
    return [info.st_mtime_ns, info.st_size]


def moment(value):
    try:
        return shared.message_timestamp(value)[0]
    except (ValueError, TypeError, OverflowError):
        return None


def words(content, kinds=("text",)):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(part["text"] for part in content if isinstance(part, dict)
                     and str(part.get("type", "")).lower() in kinds and isinstance(part.get("text"), str))


def session(ident, stamp, changed, read):
    """`stamp` says whether the chat changed since the last run, `changed` is when, in milliseconds."""
    return {"id": ident, "stamp": stamp, "changed": changed, "read": read}


def file_session(ident, path, extra, read):
    stamp = [*stamp_of(path), *extra]
    return session(ident, stamp, stamp[0] // 1_000_000, read)


def database_rows(path, sql, values=()):
    """Rows of a client's database, opened read-only."""
    database = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
    try:
        return database.execute(sql, values).fetchall()
    finally:
        database.close()


# --- Claude Code: projects/<folder>/<session>.jsonl ---

def claude_kind(line, marks):
    """Who wrote a user-role line. `marks` carries the fields that say how it was sent."""
    entry = line.get("entrypoint")
    origin = marks.get("origin")
    origin = origin.get("kind") if isinstance(origin, dict) else None
    how = marks.get("promptSource")
    if entry in CLAUDE_TYPED_IN and (how in CLAUDE_TYPED_AS or origin == "human"):
        return "user"
    if entry is None or entry in CLAUDE_TYPED_IN and how is None and origin is None:
        return "unknown"  # Older versions did not say.
    return "program"


def read_claude(path):
    found = {"cwd": "", "title": "", "messages": []}
    for _, line in json_lines(path):
        found["cwd"] = found["cwd"] or line.get("cwd") or ""
        if line.get("isSidechain") or line.get("isMeta") or line.get("isCompactSummary"):
            continue
        kind = line.get("type")
        if kind == "attachment":
            queued = line.get("attachment") or {}
            if queued.get("type") != "queued_command" or queued.get("commandMode") != "prompt" or queued.get("isMeta"):
                continue
            text, who = words(queued.get("prompt")), claude_kind(line, queued)
        elif kind in ("user", "assistant"):
            content = (line.get("message") or {}).get("content")
            if kind == "user" and isinstance(content, list) and any(
                    isinstance(part, dict) and part.get("type") == "tool_result" for part in content):
                continue
            text = words(content)
            who = "assistant" if kind == "assistant" else claude_kind(line, line)
            if kind == "user":
                text = INJECTED.sub("\n", text).strip()
                if text.startswith(CLAUDE_NOISE):
                    continue
        else:
            continue
        found["messages"].append((line.get("uuid"), line.get("timestamp"), who, text))
    return found


def claude_sessions(home):
    for path in sorted((home / "projects").glob("*/*.jsonl")):
        yield file_session(path.stem, path, (), lambda path=path: read_claude(path))


# --- Codex: sessions/YYYY/MM/DD/rollout-*.jsonl ---

def read_codex(path):
    found = {"cwd": "", "title": "", "messages": []}
    typed_session, completed, legacy = False, [], []
    for number, line in json_lines(path):
        payload = line.get("payload")
        if not isinstance(payload, dict):
            continue
        if line.get("type") == "session_meta":
            source = payload.get("source")
            typed_session = (payload.get("originator") in CODEX_TYPED_IN and payload.get("thread_source") != "subagent"
                             and not (isinstance(source, dict) and "subagent" in source))
            found["cwd"] = payload.get("cwd") or found["cwd"]
            continue
        if line.get("type") != "event_msg":
            continue
        item = payload.get("item") if payload.get("type") == "item_completed" else None
        if isinstance(item, dict) and item.get("type") in ("UserMessage", "AgentMessage"):
            target, who = completed, item["type"] == "UserMessage"
            text = words(item.get("content"), ("text", "input_text", "output_text"))
        elif payload.get("type") in ("user_message", "agent_message"):
            target, who = legacy, payload["type"] == "user_message"
            text = payload.get("message") or ""
        else:
            continue
        if who and CODEX_REQUEST in text:  # The editor extension puts its context in front of what was typed.
            text = text.rpartition(CODEX_REQUEST)[2].strip()
        target.append((f"L{number}", line.get("timestamp"), who, text))
    found["messages"] = [(key, at, ("user" if typed_session else "program") if who else "assistant", text)
                         for key, at, who, text in completed or legacy]
    return found


def codex_sessions(home):
    paths = [*(home / "sessions").glob("*/*/*/rollout-*.jsonl"), *(home / "archived_sessions").glob("rollout-*.jsonl")]
    for path in sorted(paths, key=lambda item: item.name):
        match = re.search(r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$", path.stem)
        if match:
            yield file_session(match[1], path, (), lambda path=path: read_codex(path))


# --- Antigravity CLI: history.jsonl holds what was typed, brain/<chat>/…/transcript.jsonl the whole chat ---

def read_agy(path, typed):
    found = {"cwd": typed[0].get("workspace") or "", "title": "", "messages": []}
    waiting = list(typed)
    for number, line in json_lines(path):
        source, kind, text = line.get("source"), line.get("type"), line.get("content")
        if not isinstance(text, str):
            continue
        if source == "USER_EXPLICIT" and kind == "USER_INPUT":
            request = AGY_REQUEST.search(text)
            text = request[1] if request else text
            entry = next((item for item in waiting if item.get("display", "").strip() == text.strip()), None)
            if entry:
                waiting.remove(entry)
            who = "user" if entry else "program"
        elif source == "MODEL" and kind == "PLANNER_RESPONSE":
            who = "assistant"
        else:
            continue
        found["messages"].append((str(line.get("step_index", f"L{number}")), line.get("created_at"), who, text))
    return found


def agy_sessions(home):
    history = home / "history.jsonl"
    typed = defaultdict(list)
    for _, entry in json_lines(history) if history.exists() else ():
        if entry.get("conversationId") and entry.get("type") != "slash_command":
            typed[entry["conversationId"]].append(entry)
    for ident, entries in sorted(typed.items()):
        path = home / "brain" / ident / ".system_generated" / "logs" / "transcript.jsonl"
        if shared.ATOM.fullmatch(ident) and path.is_file():
            yield file_session(ident, path, (len(entries),), lambda path=path, entries=entries: read_agy(path, entries))


# --- OpenCode: opencode.db ---

def read_opencode(home, ident, cwd, title):
    found = {"cwd": cwd or "", "title": title or "", "messages": []}
    rows = database_rows(home / "opencode.db", "select id, type, time_created, data from session_message"
                                               " where session_id = ? order by seq", (ident,))
    for key, kind, created, raw in rows:
        data = json.loads(raw)
        if kind == "user":
            # The interactive clients send the list of agents named in the prompt. `opencode run` does not.
            who, text = "user" if "agents" in data else "program", data.get("text") or ""
        elif kind == "assistant":
            who, text = "assistant", words(data.get("content"))
        else:
            continue
        found["messages"].append((key, created, who, text))
    return found


def opencode_sessions(home):
    if not (home / "opencode.db").exists():
        return
    rows = database_rows(home / "opencode.db",
                         "select s.id, s.directory, s.title, s.time_updated, count(m.id) from session_v2 s"
                         " join session_message m on m.session_id = s.id where s.parent_id is null"
                         " group by s.id order by s.id")
    for ident, cwd, title, updated, count in rows:
        yield session(ident, [updated, count], updated,
                      lambda ident=ident, cwd=cwd, title=title: read_opencode(home, ident, cwd, title))


# --- Mira: sessions/<engine>/<session>/record.json and turns.jsonl ---

# A scheduled run is recorded when it starts; its turn follows within this many milliseconds.
MIRA_SCHEDULE_WINDOW = 300_000


def mira_scheduled(home):
    """{session key: [start times of scheduled runs]}."""
    path, runs = home / "schedules" / "runs.jsonl", defaultdict(list)
    for _, run in json_lines(path) if path.exists() else ():
        if run.get("sessionKey") and run.get("kind") is None and run.get("status") != "error":
            runs[run["sessionKey"]].append(run.get("at"))
    return runs


def read_mira(path, record, mark, runs):
    """Mira marks the chats that another agent or a command started; a scheduled run is in its own log."""
    found = {"cwd": record.get("workdir") or "", "title": record.get("title") or "", "messages": []}
    pending = sorted(at for at in runs if isinstance(at, (int, float)))
    for number, turn in json_lines(path):
        at = turn.get("startedAt")
        who = "user"
        if mark is not None:
            # "command": only scripts have sent here. Not "lifted": only the agent that started it has.
            if mark.get("command") or not mark.get("lifted") or number == 0:
                who = "program"
        while pending and isinstance(at, (int, float)) and at >= pending[0] - 1000:
            if at < pending.pop(0) + MIRA_SCHEDULE_WINDOW:
                who = "program"
        key = turn.get("taskId") or f"L{number}"
        found["messages"].append((key, at, who, turn.get("prompt") or ""))
        found["messages"].append((f"{key}-reply", turn.get("updatedAt") or at, "assistant", turn.get("text") or ""))
    return found


def mira_sessions(home):
    marks_path = home / "spawned-sessions.json"
    marks = json.loads(marks_path.read_text(encoding="utf-8")).get("sessions", {}) if marks_path.exists() else {}
    scheduled = mira_scheduled(home)
    for path in sorted((home / "sessions").glob("*/*/turns.jsonl")):
        engine, ident = path.parent.parent.name, path.parent.name
        record = json.loads((path.parent / "record.json").read_text(encoding="utf-8"))
        mark, runs = marks.get(f"{engine}:{ident}"), scheduled.get(f"{engine}:{ident}", [])
        yield file_session(ident, path, (json.dumps(mark, sort_keys=True), len(runs)),
                           lambda path=path, record=record, mark=mark, runs=runs: read_mira(path, record, mark, runs))


# --- Alma: chat_threads.db ---

ALMA_TYPED = {"app", "scheduled-send"}
ALMA_CHANNELS = ("telegram", "discord", "weixin", "feishu", "slack")
ALMA_AUTOMATED = ("automated", "fromThreadId", "cronRunId", "personalRunId")


def alma_kind(marks):
    source = marks.get("source")
    if any(marks.get(name) for name in ALMA_AUTOMATED):
        return "program"
    if source in ALMA_TYPED:
        return "user"
    if source is None:
        return "unknown"
    return "channel" if str(source).startswith(ALMA_CHANNELS) else "program"


def read_alma(home, ident, cwd, title):
    found = {"cwd": cwd or "", "title": title or "", "messages": []}
    rows = database_rows(home / "chat_threads.db",
                         "select id, message, timestamp, metadata from chat_messages"
                         " where thread_id = ? and parent_tool_call_id is null order by created_at, depth", (ident,))
    for key, raw, at, extra in rows:
        message, marks = json.loads(raw), json.loads(extra or "{}")
        role, text = message.get("role"), words(message.get("parts"))
        if role == "user":
            who = "program" if text.startswith("[System:") else alma_kind(marks)
        elif role == "assistant":
            who = "assistant"
        else:
            continue
        found["messages"].append((key, at, who, text))
    return found


def alma_sessions(home):
    if not (home / "chat_threads.db").exists():
        return
    rows = database_rows(home / "chat_threads.db",
                         "select t.id, w.path, t.title, t.metadata, count(m.id), max(m.timestamp) from chat_threads t"
                         " join chat_messages m on m.thread_id = t.id left join workspaces w on w.id = t.workspace_id"
                         " where t.parent_thread_id is null and coalesce(t.is_incognito, 0) = 0"
                         " group by t.id order by t.id")
    for ident, cwd, title, extra, count, latest in rows:
        if json.loads(extra or "{}").get("isCron"):
            continue
        yield session(ident, [latest, count], moment(latest) or 0,
                      lambda ident=ident, cwd=cwd, title=title: read_alma(home, ident, cwd, title))


SESSIONS = {"claude": claude_sessions, "codex": codex_sessions, "agy": agy_sessions, "opencode": opencode_sessions,
            "mira": mira_sessions, "alma": alma_sessions}


def inside(cwd, folders):
    if "all" in folders:
        return True
    if not cwd:
        return False
    here = Path(os.path.normcase(os.path.realpath(cwd)))
    return any(here.is_relative_to(os.path.normcase(os.path.realpath(folder))) for folder in folders)


def prepare(app, ident, found, scope, start, forbidden):
    """(rows to store with their time, counts of what was not stored, what the person typed and was lost)."""
    records, skipped, lost = [], Counter(), []
    folder = Path(found["cwd"]).name or "目录不明"
    title = found["title"] or next((text for _, _, who, text in found["messages"] if who == "user"), "")
    title = shared.brief(re.sub("[⟦⟧]", "", title), 30)
    topic = f"{NAMES[app]}｜{folder}" + ("" if not title or shared.suspicious(title)
                                        or any(term in title.casefold() for term in forbidden) else f"｜{title}")
    for key, at, who, text in found["messages"]:
        if not isinstance(text, str) or not text.strip():
            continue
        try:
            milliseconds, stamp = shared.message_timestamp(at)
        except (ValueError, TypeError, OverflowError):
            skipped["invalid"] += 1
            continue
        if milliseconds < start:
            continue
        text, whole = kb_safety.public_part(text)
        text = kb_safety.sanitize_untrusted(text).strip()
        reason = None
        if not text:
            reason = "empty" if whole else "private_tag"
        else:
            if who in SOURCES:
                text = f"［{SOURCES[who]}］{text}"
            if not whole:
                text += "\n［私密标签没写完整，有一段没存］"
            screened = (text, topic, str(key), ident, scope)
            if any(shared.suspicious(value) for value in screened):
                reason = "secret"
            elif any(term in value.casefold() for value in screened for term in forbidden):
                reason = "forbidden"
            elif not isinstance(key, str) or not shared.ATOM.fullmatch(key):
                reason = "invalid"
        if reason is None:
            record = {"id": f"{app}:{ident[-12:]}#{key}", "topic": topic[:120], "text": text, "scope": scope,
                      "date": stamp.date().isoformat(), "speaker": "user" if who == "user" else "assistant",
                      "source_app": app, "thread": ident, "ts": stamp.isoformat()}
            try:
                json.dumps(record, ensure_ascii=False).encode("utf-8")
            except UnicodeEncodeError:
                reason = "invalid"
            else:
                records.append((milliseconds, record))
                reason = None if whole else "partial"
        if reason:
            skipped[reason] += 1
            if who == "user" and reason in shared.REASONS:
                lost.append(f"{stamp:%m-%d %H:%M} {topic}：{shared.REASONS[reason]}")
        if who == "unknown":
            skipped["unknown"] += 1
    return records, skipped, lost


def export(app, args, home, folders, start, excluded, forbidden):
    """Every chat of one client that the person typed in, under the chosen folders. Returns the exit code."""
    cursor = kb_sync.safe_path(args.out_root, "cursors.json")
    cursors = shared.read_cursors(cursor)
    records, skipped, lost, entries, broken = [], Counter(), [], {}, []
    looked = automated = outside = 0
    for item in SESSIONS[app](home):
        ident = item["id"]
        key = f"{app}:thread:{ident}"
        if not shared.ATOM.fullmatch(ident) or ident in excluded:
            continue
        shared.last_since(cursors, key)  # A damaged watermark stops the run before anything is stored.
        before = cursors["sources"].get(key, {})
        if before.get("seen") == item["stamp"] and before.get("start_ms", start) <= start:
            continue
        # Untouched since the starting date: nothing to store.
        if item["changed"] < start:
            continue
        try:
            found = item["read"]()
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, sqlite3.Error) as error:
            broken.append(f"{ident}（{type(error).__name__}）")
            continue
        if not any(who in ("user", "unknown") for _, _, who, _ in found["messages"]):
            automated += 1
            continue
        if not inside(found["cwd"], folders):
            outside += 1
            continue
        looked += 1
        rows, counts, missed = prepare(app, ident, found, args.scope, start, forbidden)
        records += rows
        skipped += counts
        lost += missed
        if rows:
            entries[key] = {"last_since_ms": max(at for at, _ in rows), "start_ms": start, "seen": item["stamp"]}
    out = kb_sync.safe_path(args.out_root, app)
    months, speakers = defaultdict(list), Counter()

    def add_new():
        known = shared.existing_ids(out, {record["date"][:7] for _, record in records})
        for _, record in sorted(records, key=lambda item: (item[0], item[1]["id"])):
            if record["id"] not in known:
                known[record["id"]] = record["thread"], record["ts"]
                months[record["date"][:7]].append(record)
                speakers[record["speaker"]] += 1

    if args.dry_run or not entries:
        add_new()
    else:
        args.out_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tm.repo_lock(kb_sync.safe_path(args.out_root, f"{app}-export.lock")):
            add_new()
            shared.append_months(out, months)
            latest = shared.read_cursors(cursor)
            for key, entry in entries.items():
                entry["last_since_ms"] = max(entry["last_since_ms"], shared.last_since(latest, key))
                latest["sources"][key] = entry
            shared.save_cursors(cursor, latest)
    print(f"对话原文（{NAMES[app]}）：读了 {looked} 个本人打字聊过的对话，{'预览' if args.dry_run else ''}新增 "
          f"{sum(speakers.values())} 条（本人 {speakers['user']} 条，其余 {speakers['assistant']} 条）。")
    if automated or outside:
        print(f"没有读进来：没有本人打字内容的对话 {automated} 个（脚本或别的软件调用），不在所选目录里的 {outside} 个。")
    if skipped["unknown"]:
        print(f"{shared.UNKNOWN} {skipped['unknown']} 条，存了，没有算作本人发言。")
    if lost:
        print("这些本人发言没有存全，整理时打开原对话核对：\n" + "\n".join("- " + line for line in lost))
    others = sum(skipped[reason] for reason in shared.REASONS) - len(lost)
    if others > 0:
        print(f"其余发言有 {others} 条没存全：疑似凭据、禁记词、私密标签或格式问题。")
    if broken:
        print("这些对话这次没读出来，下次再试：\n" + "\n".join("- " + line for line in broken), file=sys.stderr)
    return 1 if broken else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", required=True, choices=tuple(SESSIONS))
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--configured", action="store_true", help="按 setup.py --raw-auto 的设置导出，整理时自动运行")
    source.add_argument("--folder", action="append", help="只导出在这个目录里聊的对话，可重复；all 为不限目录")
    parser.add_argument("--since", metavar="日期", help="配合 --folder：从哪天的对话开始读")
    parser.add_argument("--home", type=Path, help="客户端的数据目录，默认按本机环境")
    parser.add_argument("--scope", type=shared.identifier, default="public")
    parser.add_argument("--out-root", type=Path, default=Path.cwd() / "raw")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    app = args.app
    try:
        args.out_root = shared.safe_root(args.out_root)
        settings = tm.settings()
        allowed, raw_exclude = settings.get("raw_sources", []), settings.get("raw_exclude", [])
        if any(not isinstance(items, list) or not all(isinstance(value, str) for value in items)
               for items in (allowed, raw_exclude)):
            raise ValueError("原文来源或排除设置格式无效。")
        if allowed and app not in allowed:
            tm.die(f"本机原文来源白名单未包含 {app}。", 2)
        chosen = settings.get("raw_auto", {}).get(app, {})
        folders = chosen.get("include", []) if args.configured else args.folder
        if not folders:
            tm.die(f"还没选要导出哪些目录里的对话。先问用户，再用 setup.py --raw-auto {app} --raw-include 目录或all 设置。", 2)
        since = chosen.get("since") if args.configured else args.since
        start = 0
        if since:
            since = since if "T" in since else since + "T00:00:00"
            since = since if re.search(r"(Z|[+-]\d\d:\d\d)$", since) else since + "+08:00"
            start = shared.message_timestamp(since)[0]
        home = args.home or Path(chosen.get("home") or raw_feed.data_home(app))
        if not home.is_dir():
            tm.die(f"这台设备上找不到 {NAMES[app]} 的数据目录：{home}", 2)
        forbidden = tuple(value.casefold() for value in settings.get("exclude", []))
        sys.exit(export(app, args, home, folders, start, set(raw_exclude), forbidden))
    except (OSError, ValueError, TypeError, KeyError, RecursionError, sqlite3.Error) as error:
        tm.die(f"无法完成导出，请核对数据目录与格式（{type(error).__name__}）。", 2)


if __name__ == "__main__":
    main()
