#!/usr/bin/env python3
"""Convert selected OpenMausBot export transcripts to local, filtered JSONL."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import kb_safety
import kb_sync
import tm

ATOM = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
MONTH = re.compile(r"[0-9]{4}-[0-9]{2}\.jsonl")
NOISE = {"activity", "digest", "event", "heartbeat", "internal", "notice", "status", "system", "tool"}
SPEAKERS = {"user": "user", "bot": "assistant", "assistant": "assistant"}
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def identifier(value):
    if not ATOM.fullmatch(value) or tm.scan_secrets(value):
        raise argparse.ArgumentTypeError("请输入不含凭据的短标识。")
    return value


def safe_root(path):
    path = path.absolute()
    return kb_sync.safe_path(Path(path.anchor), Path(*path.parts[1:]).as_posix())


def read_cursors(path):
    value = json.loads(path.read_bytes()) if path.exists() else {"format": 1, "sources": {}}
    if not isinstance(value, dict) or value.get("format") != 1 or not isinstance(value.get("sources"), dict):
        raise ValueError("水位线文件格式无效。")
    return value


def last_since(cursors, key):
    entry = cursors["sources"].get(key, {})
    value = entry.get("last_since_ms", 0) if isinstance(entry, dict) else None
    if type(value) is not int or value < 0:
        raise ValueError("水位线必须是非负毫秒时间戳。")
    return value


def verify_manifest(directory):
    path = kb_sync.safe_path(directory, "manifest.json")
    if path.exists():
        manifest = json.loads(path.read_bytes())
        if not isinstance(manifest, dict) or manifest.get("ok") is not True:
            raise ValueError("导出清单未确认成功。")


def transcript_files(directory):
    verify_manifest(directory)
    transcripts = kb_sync.safe_path(directory, "transcripts")
    if transcripts.exists():
        roots = [directory] if transcripts.is_dir() else []
    else:
        roots = []
        for child in sorted(directory.iterdir()):
            if child.name.startswith(".") or child.is_symlink() or not child.is_dir():
                continue
            folder = child / "transcripts"
            if not folder.is_symlink() and folder.is_dir():
                roots.append(child)
    if not roots:
        raise ValueError("缺少 transcripts 目录。")
    for root in roots:
        if root != directory:
            verify_manifest(root)
        transcripts = kb_sync.safe_path(root, "transcripts")
        for path in sorted(transcripts.glob("conversation-*.json")):
            path = kb_sync.safe_path(root, path.relative_to(root).as_posix())
            data = json.loads(path.read_bytes())
            if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
                raise ValueError("对话导出格式无效。")
            yield data


def message_timestamp(value):
    if type(value) is int:
        stamp = EPOCH + timedelta(milliseconds=value)
    elif isinstance(value, str):
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            raise ValueError
    else:
        raise ValueError
    milliseconds = (stamp - EPOCH) // timedelta(milliseconds=1)
    if milliseconds < 0:
        raise ValueError
    return milliseconds, stamp.astimezone(tm.TZ)


def clean(value):
    if not isinstance(value, str):
        return ""
    text, _ = kb_safety.strip_private(value)
    return kb_safety.sanitize_untrusted(text).strip()


def suspicious(value):
    return bool(tm.scan_secrets(value) or tm.SECRET_IN_URL.search(value))


def prepare_message(message, thread, title, scope, since, forbidden, excluded):
    if not isinstance(message, dict):
        return "invalid", None
    sender = message.get("from")
    role = message.get("role") or (sender if isinstance(sender, str) else None)
    speaker = SPEAKERS.get(role) if isinstance(role, str) else None
    if isinstance(sender, dict) and any(isinstance(value, str) and value in excluded
                                         for value in (sender.get("botId"), sender.get("name"))):
        return "excluded", None
    kind = message.get("kind")
    if (speaker is None
            or isinstance(kind, str) and re.split(r"[-_.]", kind.lower(), maxsplit=1)[0] in NOISE):
        return "noise", None
    if not isinstance(message.get("text"), str) or not message["text"].strip():
        return "noise", None
    msg_id = message.get("id")
    if type(msg_id) is int and msg_id >= 0:
        msg_id = str(msg_id)
    if (not isinstance(msg_id, str) or not ATOM.fullmatch(msg_id)
            or not isinstance(thread, str) or not ATOM.fullmatch(thread)):
        return "invalid", None
    try:
        milliseconds, stamp = message_timestamp(message.get("at"))
    except (ValueError, OverflowError):
        return "invalid", None
    if milliseconds < since:
        return "before", None
    try:
        text = clean(message["text"])
        topic = " ".join(clean(title).split())
    except kb_safety.PrivateTagError:
        return "private_tag", None
    if not text:
        return "empty", None
    screened = (text, topic, msg_id, thread, scope)
    if any(suspicious(value) for value in screened):
        return "secret", None
    if any(term in value.casefold() for value in screened for term in forbidden):
        return "forbidden", None
    if any(tm.has_mojibake(value) for value in screened) or any(char in topic for char in "⟦⟧"):
        return "invalid", None
    record = {"id": f"omb:{thread[:8]}#{msg_id}", "topic": topic[:120] or "OpenMausBot",
              "text": text, "scope": scope, "date": stamp.date().isoformat(), "speaker": speaker,
              "source_app": "openmausbot", "thread": thread, "ts": stamp.isoformat()}
    try:
        text.encode("utf-8")
        record["topic"].encode("utf-8")
    except UnicodeEncodeError:
        return "invalid", None
    return None, (milliseconds, record)


def prepare_batch(directory, args, since, excluded, forbidden):
    records, skipped = [], Counter()
    for data in transcript_files(directory):
        thread = data.get("threadId")
        title = data.get("label") or data.get("name")
        selectors = (thread, data.get("botId"), data.get("label"), data.get("name"), args.bot)
        if any(isinstance(value, str) and value in excluded for value in selectors):
            skipped["excluded"] += len(data["messages"])
            continue
        if args.thread and thread != args.thread:
            skipped["excluded"] += len(data["messages"])
            continue
        for message in data["messages"]:
            reason, entry = prepare_message(message, thread, title, args.scope, since, forbidden, excluded)
            if reason:
                skipped[reason] += 1
            else:
                records.append(entry)
    return records, skipped


def existing_ids(out):
    known = {}
    for path in sorted(out.glob("*.jsonl")):
        if not MONTH.fullmatch(path.name):
            continue
        path = kb_sync.safe_path(out, path.name)
        with path.open(encoding="utf-8-sig") as stream:
            for line in stream:
                if line.strip():
                    row = json.loads(line)
                    if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                        raise ValueError("已有原文流包含无效记录，已停止追加。")
                    known[row["id"]] = row.get("thread"), row.get("ts")
    return known


def update_output(args, cursor, key, records, skipped, *, write):
    out = kb_sync.safe_path(args.out_root, "openmausbot")
    known = existing_ids(out)
    months = defaultdict(list)
    newest = 0
    speakers = Counter()
    for milliseconds, record in sorted(records, key=lambda item: (item[0], item[1]["id"])):
        ref_id = record["id"]
        if ref_id in known:
            thread, timestamp = known[ref_id]
            if thread and thread != record["thread"]:
                raise ValueError("两个对话的原文锚点冲突，已停止追加。")
            # A previous run may have stored the row before cursor publication failed.
            if (thread, timestamp) == (record["thread"], record["ts"]):
                newest = max(newest, milliseconds)
            skipped["duplicate"] += 1
            continue
        known[ref_id] = record["thread"], record["ts"]
        months[record["date"][:7]].append(record)
        speakers[record["speaker"]] += 1
        newest = max(newest, milliseconds)
    if write and records:
        cursors = read_cursors(cursor)
        previous = last_since(cursors, key)
        for month, items in sorted(months.items()):
            path = kb_sync.safe_path(out, month + ".jsonl")
            before = path.read_bytes() if path.exists() else b""
            separator = b"\n" if before and not before.endswith(b"\n") else b""
            suffix = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in items).encode("utf-8")
            kb_sync.atomic_bytes(path, before + separator + suffix)
        if newest > previous or (months and key not in cursors["sources"]):
            entry = cursors["sources"].get(key, {})
            cursors["sources"][key] = entry | {"last_since_ms": max(previous, newest)}
            payload = json.dumps(cursors, ensure_ascii=False, indent=2) + "\n"
            kb_sync.atomic_bytes(cursor, payload.encode("utf-8"))
    return speakers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--from-export-dir", type=Path)
    source.add_argument("--bot", type=identifier)
    source.add_argument("--thread", type=identifier)
    parser.add_argument("--scope", type=identifier, default="public")
    parser.add_argument("--out-root", type=Path, default=Path.cwd() / "raw")
    parser.add_argument("--since-ms", type=tm.nonnegative_int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        args.out_root = safe_root(args.out_root)
        cursor = kb_sync.safe_path(args.out_root, "cursors.json")
        settings = tm.settings()
        allowed = settings.get("raw_sources", [])
        raw_exclude = settings.get("raw_exclude", [])
        if any(not isinstance(items, list) or not all(isinstance(value, str) for value in items)
               for items in (allowed, raw_exclude)):
            raise ValueError("原文来源或排除设置格式无效。")
        excluded = set(raw_exclude)
        forbidden = tuple(value.casefold() for value in settings.get("exclude", []))
        if allowed and "openmausbot" not in allowed:
            tm.die("本机原文来源白名单未包含 openmausbot。", 2)
        if (args.bot or args.thread) in excluded:
            tm.die("指定输入在本机原文排除清单内。", 2)
        if args.from_export_dir:
            directory = safe_root(args.from_export_dir)
            path_id = hashlib.sha256(str(directory).encode("utf-8")).hexdigest()[:16]
            key = f"openmausbot:export-dir:{path_id}"
            records, skipped = prepare_batch(directory, args, args.since_ms or 0, excluded, forbidden)
        else:
            selector = "--bot" if args.bot else "--thread"
            value = args.bot or args.thread
            key = f"openmausbot:{selector[2:]}:{value}"
            since = args.since_ms
            if since is None:
                since = last_since(read_cursors(cursor), key)
            # Replay the boundary millisecond because the host's --since is exclusive.
            with tempfile.TemporaryDirectory(prefix="omb-export-") as tmp:
                directory = Path(tmp) / "export"
                subprocess.run(["openmausbot", "export", selector, value, "--since", str(max(0, since - 1)),
                                "--max-files", "0", "--max-screens", "0", "--out", str(directory)],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                records, skipped = prepare_batch(directory, args, since, excluded, forbidden)
        if args.dry_run or not records:
            speakers = update_output(args, cursor, key, records, skipped, write=False)
        else:
            lock_path = kb_sync.safe_path(args.out_root, "openmausbot-export.lock")
            args.out_root.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tm.repo_lock(lock_path):
                speakers = update_output(args, cursor, key, records, skipped, write=True)
    except subprocess.CalledProcessError as error:
        tm.die(f"宿主机 OpenMausBot 导出失败（退出码 {error.returncode}）。", 2)
    except (OSError, ValueError, TypeError, RecursionError) as error:
        tm.die(f"无法完成导出，请核对输入、输出路径与数据格式（{type(error).__name__}）。", 2)
    print(f"{'预览新增' if args.dry_run else '新增'} {sum(speakers.values())} 条，跳过 {sum(skipped.values())} 条。")
    if args.dry_run:
        print(f"新增正文按说话人统计：用户 {speakers['user']} 条，助手 {speakers['assistant']} 条。")
    for reason, description in (("private_tag", "私密标签未成对"), ("secret", "疑似凭据"),
                                ("forbidden", "命中本机禁记范围"), ("invalid", "消息格式无效")):
        if skipped[reason]:
            print(f"警告：{description}，已跳过 {skipped[reason]} 条。", file=sys.stderr)


if __name__ == "__main__":
    main()
