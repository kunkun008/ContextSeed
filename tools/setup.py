#!/usr/bin/env python3
"""setup.py — 一次性初始化、任意语言配置、精准清示例与独立角色入口拼装。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("TM_ROOT", Path(__file__).resolve().parent.parent)).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb_lint
import kb_locale
import kb_sync  # noqa: E402
import tm  # noqa: E402

LANG_LINE_RE = re.compile(r"^- \*\*(?:语言约定|Language)\*\*[：:].*$", re.M)

# 内置示例卡片精确路径（校验内置内容；若卡下有新增留言则整组保留，绝不整树删除 tasks/demo/）
DEMO_BUNDLES: list[tuple[str, str, set[str]]] = [
    ("net-20261217-sync", "tasks/net/archive/2026/net-20261217-sync.md", set()),
    ("net-20261217-backup", "tasks/net/active/net-20261217-backup.md", set()),
    ("life-20261217-arrival", "tasks/life/archive/2026/life-20261217-arrival.md", set()),
    ("life-20261217-monitor", "tasks/life/active/life-20261217-monitor.md", set()),
    ("demo-20261210-backup-audit", "tasks/demo/active/demo-20261210-backup-audit.md", {"20261210-091500-daily-a1b2.md"}),
    ("demo-20261210-quick-check", "tasks/demo/active/demo-20261210-quick-check.md", set()),
    ("demo-20261120-initial-setup", "tasks/demo/archive/2026/demo-20261120-initial-setup.md", set()),
]


KNOWLEDGE_CHOICES = {"": "off", "1": "off", "2": "cards", "3": "extended",
                     "off": "off", "cards": "cards", "extended": "extended"}


def ask_knowledge(lang: str) -> str:
    print(kb_locale.t("setup_knowledge", lang))
    while True:
        choice = input(kb_locale.t("setup_knowledge_choice", lang)).strip().lower()
        if choice in KNOWLEDGE_CHOICES:
            return KNOWLEDGE_CHOICES[choice]
        print(kb_locale.t("setup_knowledge_invalid", lang))


def ask_raw(lang: str, default: str = "off") -> str:
    print(kb_locale.t("setup_raw", lang))
    while True:
        choice = input(kb_locale.t("setup_raw_choice", lang, default=default)).strip().lower()
        if not choice:
            return default
        if choice in ("n", "1"):
            return "off"
        if choice in ("y", "2"):
            return "on"
        print(kb_locale.t("setup_raw_invalid", lang))


ENTRY_START = b"<!-- contextseed:entry:start -->"
ENTRY_END = b"<!-- contextseed:entry:end -->"
ENTRY_SEPARATOR = b"<!-- contextseed:entry:added-newline -->"
ENTRY_LINE_END = rb"\r\n|\n|\r"
ENTRY_SCOPE_CHOICES = {"": "local", "1": "local", "2": "project", "3": "global"}


def ask_entry_scope(lang: str) -> str:
    while True:
        choice = input(kb_locale.t("setup_scope_choice", lang)).strip()
        if choice in ENTRY_SCOPE_CHOICES:
            return ENTRY_SCOPE_CHOICES[choice]
        print(kb_locale.t("setup_scope_invalid", lang))


def entry_target(path: Path) -> Path:
    # Check the supplied path before resolving it so links followed by ".." also fail.
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError(f"入口文件及其上级目录不能使用符号链接：{path}")
    target = path.resolve()
    if target.parent == ROOT and target.name.casefold() in {"agents.md", "claude.md", "gemini.md"}:
        raise ValueError(f"不能将本库的入口设为接入目标：{target}")
    if target.exists() and not target.is_file():
        raise ValueError(f"入口目标必须是普通文件：{target}")
    return target


def managed_entry_span(body: bytes) -> tuple[int, int] | None:
    counts = body.count(ENTRY_START), body.count(ENTRY_END)
    if counts == (0, 0):
        return None
    if counts == (1, 1):
        start = re.search(rb"(?<![^\r\n])" + ENTRY_START + rb"(?=" + ENTRY_LINE_END + rb")", body)
        end = re.search(rb"(?<![^\r\n])" + ENTRY_END + rb"(?=" + ENTRY_LINE_END + rb"|\Z)", body)
        if start and end and start.end() < end.start():
            return start.start(), end.end()
    raise ValueError("入口文件的受管标记不完整、重复或位置无效。")


def update_entry(body: bytes, pointer: bytes | None) -> tuple[bytes, bool]:
    bom = b"\xef\xbb\xbf" if body.startswith(b"\xef\xbb\xbf") else b""
    content = body[len(bom):]
    span = managed_entry_span(content)
    if span is None and pointer is None:
        return body, False

    if span is None:
        newline_match = re.search(ENTRY_LINE_END, content)
        newline = newline_match[0] if newline_match else b"\n"
        # Record a line break added after an unterminated user line for exact uninstall.
        added_separator = bool(content and not content.endswith((b"\r", b"\n")))
        prefix = content + (newline if added_separator else b"")
        suffix = newline
    else:
        start, end = span
        newline = re.match(ENTRY_LINE_END, content[start + len(ENTRY_START):])[0]
        prefix, suffix = content[:start], content[end:]
        added_separator = ENTRY_SEPARATOR in content[start:end].splitlines()
        if pointer is None:
            suffix = re.sub(rb"^(?:" + ENTRY_LINE_END + rb")", b"", suffix, count=1)
            if added_separator and (not suffix or suffix.startswith((b"\r", b"\n"))):
                prefix = prefix.removesuffix(newline)
            return bom + prefix + suffix, True

    lines = [ENTRY_START, *pointer.splitlines()]
    if added_separator:
        lines.append(ENTRY_SEPARATOR)
    lines.append(ENTRY_END)
    return bom + prefix + newline.join(lines) + suffix, True


def write_entry(path: Path, target: Path, before: bytes | None, after: bytes) -> None:
    mode = stat.S_IMODE(target.stat().st_mode) if before is not None else None
    fd, temp = tempfile.mkstemp(prefix=".contextseed-entry-", dir=target.parent)
    temporary = Path(temp)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(after)
            stream.flush()
            if mode is not None:
                temporary.chmod(mode)
            os.fsync(stream.fileno())
        if entry_target(path) != target or (target.read_bytes() if target.exists() else None) != before:
            raise ValueError(f"入口文件在写入前已变动，请重新核对：{path}")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def markdown_code(text: str) -> str:
    longest_run = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest_run + 1)
    return f"{fence} {text} {fence}" if longest_run else f"{fence}{text}{fence}"


def manage_entries(paths: list[str], attach: bool, lang: str) -> None:
    pointer = None
    if attach:
        root = ROOT.as_posix()
        if any(mark.decode() in root for mark in (ENTRY_START, ENTRY_END, ENTRY_SEPARATOR)) or set(root) & {"\r", "\n"}:
            raise ValueError("库路径不能含换行或受管标记。")
        quoted = re.sub(r'([\\$"`])', r'\\\1', root)
        pointer = kb_locale.t("setup_external_entry", lang,
                              root=markdown_code(root), entry=markdown_code(root + "/AGENTS.md"),
                              task=markdown_code(f'python3 "{quoted}/tools/tm.py"'),
                              context=markdown_code(f'python3 "{quoted}/tools/context.py"'),
                              override=markdown_code(f'TM_ROOT="{quoted}"')).encode("utf-8")

    changes = {}
    for value in paths:
        path = Path(value).expanduser().absolute()
        target = entry_target(path)
        if target in changes:
            continue
        if attach and not target.parent.is_dir():
            raise ValueError(f"入口文件的上级目录不存在：{target.parent}")
        before = target.read_bytes() if target.exists() else None
        try:
            after, found = update_entry(before or b"", pointer)
        except ValueError as exc:
            raise ValueError(f"{target}：{exc}") from exc
        changes[target] = path, before, after, found

    for target, (path, before, after, found) in changes.items():
        if found and after != before:
            write_entry(path, target, before, after)
        result = "setup_entry_attached" if attach else "setup_entry_removed" if found else "setup_entry_missing"
        print(kb_locale.t(result, lang, path=target))


def mask_url(url: str) -> str:
    return tm.SECRET_IN_URL.sub(r"\1***@", url)


def update_agents_language(lang: str) -> bool:
    p = ROOT / "AGENTS.md"
    if not p.exists():
        tm.die("找不到根目录 AGENTS.md。")
    text = p.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    new_line = (
        f"- **语言约定**：一律使用 **{lang}** 回复用户并编写任务卡标题与正文"
        "（可通过 `tools/setup.py --lang \"<任意语言>\"` 随时修改）。目录名、文件名、卡号与元数据键名保持英文 ASCII。"
    )
    if LANG_LINE_RE.search(text):
        updated = LANG_LINE_RE.sub(lambda match: new_line + ("\r" if match[0].endswith("\r") else ""),
                                   text, count=1)
    else:
        separator = newline if text and not text.endswith(("\r", "\n")) else ""
        updated = text + separator + new_line + newline
    if updated != text:
        kb_sync.atomic_bytes(p, updated.encode("utf-8"))
        return True
    return False


def compile_role_entry(role_name: str, out_dir: Path, mirror_clients: bool) -> list[Path]:
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",role_name):
        tm.die("非法岗位短名")
    role = tm.ROLES_DIR / role_name / "AGENT.md"
    if not role.is_file():
        role = ROOT / "roles" / f"{role_name}.md"
    if not role.is_file():
        tm.die("找不到岗位说明")
    combined = (f"处理此岗位任务时，在工作库 `{ROOT}` 下读取 `AGENTS.md` 和 "
                f"`{role.relative_to(ROOT).as_posix()}`，并在该库根目录运行任务命令。\n")
    names = ["AGENTS.md","CLAUDE.md","GEMINI.md"] if mirror_clients else ["AGENTS.md"]
    for name in names:
        dst = out_dir/name
        if dst.is_symlink() or (dst.exists() and dst.read_text(encoding="utf8")!=combined):
            tm.die(f"已有不同内容，拒绝覆盖：{dst}")
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name in names:
        dst = out_dir / name
        tm.atomic_write(dst, combined)
        written.append(dst)
    return written


BUILTIN_HASH = {"net-20261217-sync.md":"ae4e8514b34a5ed47515f43d2a99e6d582c6c9ae806c51720079127f1abd5357", "net-20261217-backup.md":"46e998508da5c648f1e1e21731dbec49a11479188c316166ec769f1ad9bf1025", "life-20261217-arrival.md":"eb07b3839fe0d8d1ba35e7a97ad5a0043c37d0478479fecafd740e7704f350c5", "life-20261217-monitor.md":"5214f44c96ba65ef321ccc8f36315a35a21f50a65f234822e0b22cf2eb3f5aa4", 'demo-20261120-initial-setup.md': 'e4d4ff37c27571fbaae9359867b0611976d1d3b4138f4f0ac68b45562dafd6bd', 'demo-20261210-backup-audit.md': '2d4a36de3cdc07aadfb2c97b102b8dda226fa6f2401dd9c14980571f523a25dd', 'demo-20261210-quick-check.md': '6074fe1ea36318dee1599369c21cea2ad9eea2e4e4d6a103028025224cc11401', '20261210-091500-daily-a1b2.md': 'f746b364d728af3608d006b69407df58f71d5af1fb425487cec2be467fcb3fe9'}

def clean_demo() -> tuple[list[Path], list[str]]:
    removed, preserved = [], []
    with tm.repo_lock():
        for tid, card_rel, builtin_notes in DEMO_BUNDLES:
            fp = ROOT / card_rel
            notes = tm.inbox_notes(tid) if "/archive/" not in card_rel else []
            extra = [np for np in notes if np.name not in builtin_notes]
            if any(x.is_symlink() or hashlib.sha256(x.read_text(encoding="utf-8").encode()).hexdigest()!=BUILTIN_HASH.get(x.name) for x in [fp,*notes] if x.exists()):
                preserved.append(f"{card_rel}（内容已修改）")
                continue
            if extra:
                preserved.append(f"{card_rel}（含新增留言 {len(extra)} 条）")
                continue
            if fp.exists():
                fp.unlink()
                removed.append(fp)
            for np in notes:
                np.unlink()
                removed.append(np)

        for d in (tm.TASKS_DIR / "demo" / "inbox" / "demo-20261210-backup-audit", tm.TASKS_DIR / "demo" / "inbox", tm.ARCHIVE_DIR / "2026"):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        if removed:
            idx_paths = tm.rebuild_indexes()
            if tm.in_git_repo():
                tm.git_commit_paths("setup: remove built-in demo examples and rebuild indexes", [*removed, *idx_paths])
    return removed, preserved


def configure_remote(detach_origin: bool, remote_url: str | None) -> None:
    if not tm.in_git_repo():
        return
    if detach_origin and remote_url:
        tm.die("--detach-origin 与 --remote 不能同时使用。")
    has_origin = tm.run_git("remote", "get-url", "origin").returncode == 0

    if detach_origin:
        if has_origin:
            r = tm.run_git("remote", "remove", "origin")
            if r.returncode != 0 or tm.run_git("remote", "get-url", "origin").returncode == 0:
                tm.die(f"移除 origin 失败：{tm.clean_git_err(r)}", 3)
            print("✓ 已移除公开模板自带的 origin（当前为纯本机模式）")
        return

    if remote_url:
        target = remote_url.strip()
        if not target:
            tm.die("--remote 地址不能为空。")
        if has_origin:
            unset_r = tm.run_git("config", "--unset-all", "remote.origin.pushurl")
            if unset_r.returncode not in (0, 5):
                tm.die(f"清理旧 pushurl 失败：{tm.clean_git_err(unset_r)}", 3)
            r = tm.run_git("remote", "set-url", "origin", target)
        else:
            r = tm.run_git("remote", "add", "origin", target)
        if r.returncode != 0:
            tm.die(f"配置远端 origin 失败：{tm.clean_git_err(r)}", 3)
        fetch_urls = [u.strip() for u in tm.run_git("remote", "get-url", "--all", "origin").stdout.splitlines() if u.strip()]
        push_urls = [u.strip() for u in tm.run_git("remote", "get-url", "--push", "--all", "origin").stdout.splitlines() if u.strip()]
        if fetch_urls != [target] or push_urls != [target]:
            tm.die(f"远端读回校验不一致（期望 {mask_url(target)}）。", 3)
        print(f"✓ 已配置并核验私有远端 origin：{mask_url(target)}")
        return

    if has_origin:
        push_urls = [mask_url(u.strip()) for u in tm.run_git("remote", "get-url", "--push", "--all", "origin").stdout.splitlines() if u.strip()]
        print(f"⚠️ 提示：当前 origin 推送目标为 {', '.join(push_urls) or '未知'}；首次 sync 推送前请确认它是私有仓库，或用 --detach-origin / --remote 切换。")


def update_gitignore(kb_root):
    path = ROOT / ".gitignore"
    if path.is_symlink():
        tm.die(".gitignore 不能使用符号链接。", 2)
    original = path.read_bytes().decode("utf-8") if path.exists() else ""
    patterns = ["/knowledge/.agent-work/writer.lock"]
    if kb_root is not None and kb_root.is_relative_to(ROOT):
        relative = kb_root.relative_to(ROOT) / ".agent-work/writer.lock"
        escaped = "".join("\\" + char if char in "[]*?\\ " else char
                          for char in relative.as_posix())
        patterns.append("/" + escaped)
    existing = set(original.splitlines())
    missing = list(dict.fromkeys(rule for rule in patterns if rule not in existing))
    if not missing:
        return False
    newline = "\r\n" if "\r\n" in original else "\n"
    separator = newline if original and not original.endswith(("\r", "\n")) else ""
    content = original + separator + newline.join(missing) + newline
    kb_sync.atomic_bytes(path, content.encode("utf-8"))
    return True


def real_tasks_exist():
    demos = {ROOT / relative: (tid, builtin_notes) for tid, relative, builtin_notes in DEMO_BUNDLES}
    for key, paths in tm.card_locations().items():
        if not tm.CARD_ID_RE.fullmatch(key):
            continue
        for path in paths:
            if path not in demos:
                return True
            tid, builtin_notes = demos[path]
            if (hashlib.sha256(path.read_bytes()).hexdigest() != BUILTIN_HASH[path.name]
                    or any(note.name not in builtin_notes for note in tm.inbox_notes(tid))):
                return True
    return False


def ask_baseline(lang):
    while True:
        answer = input(kb_locale.t("setup_baseline", lang)).strip().lower()
        if answer in ("", "是", "yes", "y"):
            return True
        if answer in ("否", "no", "n"):
            return False
        print(kb_locale.t("setup_baseline_invalid", lang))


def short_identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value) or tm.scan_secrets(value):
        raise argparse.ArgumentTypeError("请输入 1–64 位的来源或排除短标识，不得含凭据。")
    return value


def write_missing(path, text):
    # Exclusive creation also protects a file created while setup was running.
    try:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    except FileExistsError:
        if not path.is_file() or path.is_symlink():
            raise


def initialize_knowledge(root, locale):
    name = lambda key: kb_locale.t("kb_" + key, locale)
    home, catalog, archive = (name(key) for key in ("home", "catalog", "archive"))
    about, communication = name("about"), name("communication")
    pending, changelog = name("pending"), name("changelog")
    today = tm.now_str()[:10]
    pages = {
        f"{home}.md": f"# {home}\n\n- [[{about}/{about}|{about}]]\n",
        f"{changelog}.md": f"# {changelog}\n",
        f"{pending}.md": f"# {pending}\n\n{name('pending_text')}\n",
        "AGENTS.md": f"# AGENTS.md\n\n{name('rules')}\n",
        f"{about}/{about}.md": (
            f"---\ntype: map\nupdated: {today}\n---\n\n# {about}\n\n"
            f"- [[{communication}]] · {name('communication_summary')}\n"
        ),
        f"{about}/{communication}.md": (
            f"---\nsummary: {json.dumps(name('communication_summary'), ensure_ascii=False)}\n"
            f"aliases: []\nstatus: current\nupdated: {today}\n---\n\n# {communication}\n"
        ),
    }
    for folder in (about, archive):
        kb_sync.safe_path(root, folder).mkdir(parents=True, exist_ok=True)
    for relative, body in pages.items():
        write_missing(kb_sync.safe_path(root, relative), body)
    if not kb_sync.safe_path(root, catalog + ".md").exists():
        kb_lint.audit(root, write=True, create_only=True)


def append_knowledge_entry(root, locale, lang):
    path = ROOT / "AGENTS.md"
    original = path.read_bytes()
    text = original.decode("utf-8")
    relative = Path(os.path.relpath(root, ROOT)).as_posix() if root.anchor == ROOT.anchor else root.as_posix()
    catalog = kb_locale.t("kb_catalog", locale)
    existing = re.search(r"本机(?:个人)?知识库在|(?:本地|长期)知识(?:库)?在|for local knowledge|local knowledge base", text, re.I)
    if "knowledge/" in text or f"{relative}/" in text or existing:
        return False
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    separator = newline if original and not original.endswith((b"\r", b"\n")) else b""
    entry = kb_locale.t("setup_entry", lang, root=relative, index=catalog)
    kb_sync.atomic_bytes(path, original + separator + entry.encode("utf-8") + newline)
    return True


def configure_obsidian(path):
    existing = json.loads(path.read_bytes()) if path.exists() else {}
    if not isinstance(existing, dict):
        raise ValueError("Obsidian graph.json 须为 JSON 对象。")
    desired = existing | {
        "search": '-path:"档案/" -path:"Archive/" -file:AGENTS -file:目录 -file:Index '
                  '-file:更新记录 -file:Changelog -file:待定 -file:Pending',
        "hideUnresolved": True,
    }
    if desired != existing:
        kb_sync.atomic_bytes(path, (json.dumps(desired, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description="初始化工作记忆库（任意语言）、建首卡清示例或拼装独立岗位入口。")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--lang", help="任意语言（如 简体中文、English、日本語、Español）")
    ap.add_argument("--actor", help="本机默认署名")
    ap.add_argument("--mode",choices=("solo","shared","roles"),help="单人、共享对话、固定岗位")
    ap.add_argument("--knowledge",choices=("off","cards","extended"),help="关闭（首次默认）、仅从任务卡整理、另加长期授权的摘录")
    ap.add_argument("--raw", choices=("off", "on"), help="独立设置本机原文层，首次默认关闭，extended 兼容默认开启")
    ap.add_argument("--kb-root",help="知识库目录，默认 knowledge")
    ap.add_argument("--baseline-existing", action="store_true", help="开启知识库后记录存量任务卡基线")
    ap.add_argument("--raw-source", action="append", type=short_identifier, help="原文来源白名单短标识，可重复")
    ap.add_argument("--raw-exclude", action="append", type=short_identifier, help="原文排除短标识，可重复")
    ap.add_argument("--review-cadence", choices=("session", "weekly", "manual"), help="整理频率偏好")
    ap.add_argument("--obsidian", action="store_true", help="显式配置 Obsidian 图谱")
    ap.add_argument("--exclude",action="append",help="本机不允许记录的字面词，重复传入多个。不要传秘密。")
    ap.add_argument("--show",action="store_true",help="只读显示设置概况")
    ap.add_argument("--remote", help="配置私有 Git 远端地址")
    ap.add_argument("--detach-origin", action="store_true", help="移除公开模板 origin，切纯本机模式")
    ap.add_argument("--first-id")
    ap.add_argument("--first-domain")
    ap.add_argument("--first-slug")
    ap.add_argument("--first-title", help="顺手建首卡的标题（建完自动清理内置示例）")
    ap.add_argument("--first-next")
    ap.add_argument("--first-light", action="store_true")
    ap.add_argument("--clean-demo", action="store_true")
    ap.add_argument("--role", help="拼装指定岗位（agents/<角色>/AGENT.md）")
    entries = ap.add_mutually_exclusive_group()
    entries.add_argument("--attach-entry", action="append", metavar="PATH", help="向指定规则文件追加或更新受管指针，可重复")
    entries.add_argument("--remove-entry", action="append", metavar="PATH", help="从指定规则文件移除受管指针，可重复")
    ap.add_argument("--out", help="配合 --role：输出目录")
    ap.add_argument("--all-clients", action="store_true")
    ap.add_argument("--gemini-entry", choices=("short","full"), help="只在能读取 AGENTS.md 的客户端选 short")
    args = ap.parse_args()

    if args.show and len(sys.argv)!=2:
        tm.die("--show 是独立的只读查询，请勿同时指定其他操作。",2)
    defaults = vars(ap.parse_args([]))
    options = {name for name, value in vars(args).items() if value != defaults[name]}
    if args.attach_entry or args.remove_entry:
        if options - {"attach_entry", "remove_entry", "lang"}:
            ap.error("--attach-entry / --remove-entry 只能与 --lang 一起使用。")
        lang = tm.one_line(args.lang or tm.settings().get("language", "简体中文"), "语言")
        try:
            manage_entries(args.attach_entry or args.remove_entry, bool(args.attach_entry), lang)
        except (OSError, RuntimeError, ValueError) as exc:
            tm.die(str(exc), 2)
        return

    standalone_role = args.role and options <= {"role", "out", "all_clients", "yes"}
    if standalone_role:
        if not args.out:
            tm.die("--role 必须配合 --out <目标目录>。")
        out_dir = Path(args.out).resolve()
        if out_dir == ROOT:
            tm.die("禁止覆盖共享仓库根目录 AGENTS.md。")
        written = compile_role_entry(args.role, out_dir, args.all_clients)
        print(f"✓ 已为岗位「{args.role}」拼装入口到 {out_dir}：{', '.join(p.name for p in written)}")
        return

    if options == {"clean_demo"}:
        tm.protect_origin()
        removed, preserved = clean_demo()
        print(f"✓ 已清理 {len(removed)} 个内置示例（保留 templates/）" if removed else "没有可清理的内置示例。")
        if preserved:
            print(f"已保留含新留言的示例卡：{', '.join(preserved)}")
        return

    cfg = tm.settings()
    if args.show:
        summary = {k: cfg.get(k) for k in ("language", "default_actor", "mode", "knowledge", "kb_root")}
        summary.update(configured=bool(cfg), ask_before_setup=[] if cfg else ["knowledge", "raw", "entry_scope"],
                       raw=cfg.get("raw", "off"), exclusions=len(cfg.get("exclude", [])),
                       raw_sources=cfg.get("raw_sources", []), raw_exclude=cfg.get("raw_exclude", []),
                       review_cadence=cfg.get("review_cadence", "session"))
        print(json.dumps(summary, ensure_ascii=False))
        return
    lang = tm.one_line(args.lang or cfg.get("language","简体中文"),"语言")
    if not args.yes and not sys.stdin.isatty():
        tm.die(kb_locale.t("setup_noninteractive", lang), 2)
    if args.role:
        ap.error("--role 只能与 --out、--all-clients、--yes 一起使用。")

    first_setup = not cfg
    actor = tm.one_line(args.actor or cfg.get("default_actor","助手"),"署名")
    knowledge = args.knowledge or cfg.get("knowledge")
    raw = args.raw if first_setup else args.raw or cfg.get("raw", "off")
    first_title = args.first_title
    first_domain = args.first_domain if args.first_domain is not None else "misc"
    first_slug = args.first_slug if args.first_slug is not None else "first-task"
    first_next = args.first_next if args.first_next is not None else "梳理第一步"
    entry_scope = None
    detach_origin, remote_url = args.detach_origin, args.remote
    baseline = args.baseline_existing

    if not args.yes:
        lang = input(kb_locale.t("setup_language", lang, default=lang)).strip() or lang
        actor = input(kb_locale.t("setup_actor", lang, default=actor)).strip() or actor
        if knowledge is None:
            knowledge = ask_knowledge(lang)
        if raw is None:
            raw = ask_raw(lang, default="on" if knowledge == "extended" else "off")
        if first_setup:
            entry_scope = ask_entry_scope(lang)
        if (not baseline and cfg.get("knowledge", "off") == "off"
                and knowledge in ("cards", "extended") and real_tasks_exist()):
            baseline = ask_baseline(lang)
        if tm.in_git_repo() and not detach_origin and not remote_url:
            cur_r = tm.run_git("remote", "get-url", "--push", "--all", "origin")
            if cur_r.returncode == 0:
                shown = ", ".join(mask_url(u.strip()) for u in cur_r.stdout.splitlines() if u.strip())
                ch = input(kb_locale.t("setup_remote", lang, remote=shown)).strip()
                if ch.lower() == "local":
                    detach_origin = True
                elif ch:
                    remote_url = ch
        if not first_title:
            first_title = input(kb_locale.t("setup_first", lang)).strip()
            if first_title:
                first_domain = input(kb_locale.t("setup_domain", lang, default=first_domain)).strip() or first_domain
                first_next = input(kb_locale.t("setup_next", lang, default=first_next)).strip() or first_next

    knowledge = knowledge or "off"
    raw = raw or ("on" if knowledge == "extended" else "off")
    cfg.update(language=tm.one_line(lang,"语言"), default_actor=tm.one_line(actor,"署名"),
               mode=args.mode or cfg.get("mode","solo"), knowledge=knowledge, raw=raw,
               kb_root=args.kb_root or cfg.get("kb_root","knowledge"))
    cfg["review_cadence"] = args.review_cadence or cfg.get("review_cadence", "session")
    for key, values in (("raw_sources", args.raw_source), ("raw_exclude", args.raw_exclude)):
        if values is not None:
            cfg[key] = list(dict.fromkeys(values))
    if args.exclude is not None:
        cfg["exclude"] = [tm.one_line(x,"禁记词") for x in args.exclude]
    if tm.scan_secrets(json.dumps(cfg,ensure_ascii=False)):
        tm.die("设置不能含凭据。",2)
    kb_root = None
    if cfg["knowledge"] != "off":
        try:
            configured = ROOT / cfg["kb_root"]
            if any(path.is_symlink() for path in (configured, *configured.parents)):
                raise ValueError("知识库路径不能使用符号链接。")
            kb_root = kb_sync.knowledge_root(ROOT, cfg["kb_root"])
            if kb_root == ROOT:
                raise ValueError("知识库须使用独立目录。")
        except ValueError as exc:
            tm.die(str(exc), 2)
    try:
        cursor = kb_sync.safe_path(ROOT, "raw/cursors.json") if raw == "on" else None
    except ValueError as exc:
        tm.die(str(exc), 2)
    tm.verify_entry_mirrors()
    configure_remote(detach_origin, remote_url)
    tm.protect_origin()
    with tm.repo_lock():
        tm.verify_entry_mirrors()
        agents_changed = False
        if kb_root is not None:
            try:
                locale = kb_locale.layout_locale(kb_root, lang)
                graph = kb_sync.safe_path(kb_root, ".obsidian/graph.json") if args.obsidian else None
                with kb_sync.writer_lock(kb_root, tm.repo_lock):
                    initialize_knowledge(kb_root, locale)
                    if graph is not None:
                        configure_obsidian(graph)
                    if baseline:
                        import context
                        history = kb_sync.safe_path(kb_root, ".agent-work/history.json")
                        context.process(argparse.Namespace(cmd="collect", active_only=False, since=None,
                                                           baseline=True, feed_events=(), feed=None), history)
                if not (ROOT / "AGENTS.md").exists():
                    write_missing(ROOT / "AGENTS.md", "# AGENTS.md\n")
                    agents_changed = True
            except (ValueError, KeyError, TypeError, OSError) as exc:
                tm.die("知识库初始化失败，请核对路径和数据格式：" + type(exc).__name__, 2)
        ignore_changed = update_gitignore(kb_root)
        if cursor is not None:
            try:
                cursor.parent.mkdir(exist_ok=True)
                write_missing(cursor, '{"format": 1, "sources": {}}\n')
            except OSError as exc:
                tm.die("原文层初始化失败，请核对 raw/ 和游标文件：" + type(exc).__name__, 2)
        tm.atomic_write(tm.LOCAL_CFG, json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
        agents_changed = update_agents_language(lang) or agents_changed
        if kb_root is not None:
            agents_changed = append_knowledge_entry(kb_root, locale, lang) or agents_changed
        mirrors, idx_paths = tm.sync_entry_mirrors(args.gemini_entry), tm.rebuild_indexes()
        if tm.in_git_repo():
            to_commit = [*idx_paths, *mirrors, *([ROOT / "AGENTS.md"] if agents_changed else [])]
            if ignore_changed:
                to_commit.append(ROOT / ".gitignore")
            tm.git_commit_paths(f"setup: configure language ({lang}), indexes, and mirrors", to_commit)

    print(f"✓ 已初始化（language={lang}, default_actor={actor}），同步入口镜像并重建索引。")
    if agents_changed:
        print("已更新工作区入口。")
    if first_setup and args.yes and (args.knowledge is None or args.raw is None):
        if args.knowledge is None:
            print(kb_locale.t("setup_knowledge_default", lang))
        print(kb_locale.t("setup_confirm_core", lang, knowledge=knowledge, raw=raw))
    if first_setup:
        print(kb_locale.t("setup_scope_" + (entry_scope or "confirm"), lang))
    if cfg["mode"]=="shared":
        print("共享对话建卡通常省略 --owner，除非使用者指定固定负责人。")
    print("配置完成后，请核对同一条消息中的跟进、决定与灵感。先 find 查重，需要等待回复可 new --status waiting，留待以后用 new --idea 或 --todo。只读或禁记时不写。")
    if first_title:
        tm.cmd_new(argparse.Namespace(
            id=args.first_id, domain=None if args.first_id else first_domain, slug=None if args.first_id else first_slug,
            title=first_title, owner=None if cfg["mode"]=="shared" else actor, next=first_next, kb="none", tags="", summary=None, light=args.first_light, _no_push=True,
        ))
        removed, preserved = clean_demo()
        if removed:
            print(f"✓ 已清理 {len(removed)} 个内置示例（保留 templates/）")
        if preserved:
            print(f"✓ 已保留：{', '.join(preserved)}")
    elif args.clean_demo:
        removed, _ = clean_demo()
        if removed:
            print(f"✓ 已清理 {len(removed)} 个内置示例（保留 templates/）")
    print(f"✓ 自检通过：Python {sys.version.split()[0]} / UTF-8 / 文件锁与原子写入正常")


if __name__ == "__main__":
    main()
