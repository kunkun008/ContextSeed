"""Where each client keeps its rules and permissions, and the smallest change that lets it use this library.

Pure text transforms and paths; setup.py does the reading, backing up and writing. A grant covers the
library folder and its own two commands, nothing else. Whatever cannot be changed safely raises Manual.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

CLIENTS = ("claude", "codex", "agy", "opencode")
NAMES = {"claude": "Claude Code", "codex": "Codex", "agy": "Antigravity CLI (agy)", "opencode": "OpenCode"}
# Each client sets these in the commands it runs. Alma blanks Claude's, so an empty value does not count.
MARKERS = {"claude": ("CLAUDECODE",), "codex": ("CODEX_THREAD_ID",),
           "agy": ("ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID"), "opencode": ("OPENCODE",)}
COMMANDS = ("tools/tm.py", "tools/context.py")
# Where the assistant writes files itself. Task cards and tools stay behind the commands.
WRITABLE = ("docs", "bots")


class Manual(ValueError):
    """This file cannot be changed safely. The message says what to add by hand."""


def detect(env=None) -> list[str]:
    env = os.environ if env is None else env
    return [client for client, names in MARKERS.items() if any(env.get(name) for name in names)]


def python_command() -> str:
    """How generated commands start Python: the plain name, or this interpreter's own path when the
    plain name is missing or older than 3.11 (an old system Python beside a private newer one)."""
    name = "python" if os.name == "nt" else "python3"
    if found := shutil.which(name):
        try:
            check = [found, "-c", "import sys; sys.exit(sys.version_info < (3, 11))"]
            if subprocess.run(check, capture_output=True, timeout=20).returncode == 0:
                return name
        except (OSError, subprocess.SubprocessError):
            pass
    path = Path(sys.executable).as_posix()
    if re.search(r"[^\w./:~+-]", path):
        return '"' + re.sub(r'([\\$"`])', r'\\\1', path) + '"'
    return path


def client_home(client: str) -> Path:
    home = Path.home()
    if client == "claude":
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude").expanduser()
    if client == "codex":
        return Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    if client == "agy":
        return home / ".gemini"
    return Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "opencode"


def _text_in(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""
    except OSError:
        return ""


def rule_file(client: str, project: Path | None = None) -> tuple[Path, str | None]:
    """The file this client really reads, and a note key when that is not the usual one."""
    folder = project or client_home(client)
    if client == "claude":
        # The pointer holds paths of this device, so a project gets the file meant to stay local.
        return folder / ("CLAUDE.local.md" if project else "CLAUDE.md"), None
    if client == "codex":
        override = folder / "AGENTS.override.md"
        return (override, "connect_override") if _text_in(override).strip() else (folder / "AGENTS.md", None)
    if client == "agy":
        if project:
            return folder / "GEMINI.md", None
        other = folder / "config" / "GEMINI.md"
        return (other if "contextseed:entry:start" in _text_in(other) else folder / "GEMINI.md"), None
    path = folder / "AGENTS.md"
    fallback = Path.home() / ".claude" / "CLAUDE.md"
    # Creating AGENTS.md would silently stop OpenCode from reading the CLAUDE.md it falls back to.
    if not project and not path.exists() and _text_in(fallback).strip():
        return fallback, "connect_opencode_fallback"
    return path, None


def grant_file(client: str, project: Path | None = None) -> Path | None:
    if client == "claude":
        return project / ".claude" / "settings.local.json" if project else client_home(client) / "settings.json"
    if client == "codex":
        return client_home(client) / "config.toml"
    if client == "agy":
        return client_home(client) / "antigravity-cli" / "settings.json"
    return None  # OpenCode runs commands and reads other folders without extra settings.


def hook_file(client: str, project: Path | None = None) -> Path | None:
    if client == "claude":
        return grant_file(client, project)
    if client == "codex":
        return client_home(client) / "hooks.json"
    return None


def check_root(root: Path) -> str:
    """The library path as a permission rule can carry it. Refuse a path that would grant more than the library."""
    text = root.as_posix()
    if root == Path(root.anchor) or Path.home().resolve().is_relative_to(root):
        raise Manual("工作库不能是根目录、用户主目录或它的上级目录，放行范围会过大。")
    if any(mark in text for mark in '*?()[]{}"\'`$\\\r\n'):
        raise Manual("工作库路径里有引号、括号或通配符，权限规则无法准确表达，请在客户端里手动批准。")
    return text


def grants(client: str, root: Path) -> dict[str, list[str]]:
    """What to add, as list name -> items."""
    text = check_root(root)
    python = python_command()
    if client == "claude":
        # Claude Code writes an absolute path as //path, and C:/x as //c/x.
        absolute = "//" + re.sub(r"^([A-Za-z]):", lambda m: m[1].lower(), text).lstrip("/")
        return {"additionalDirectories": [text],
                "allow": [f'Bash({python} "{text}/{name}" *)' for name in COMMANDS]
                         + [f"Edit({absolute}/{name}/**)" for name in WRITABLE]}
    if client == "agy":
        return {"allow": [f"command({python} {text}/{name})" for name in COMMANDS]
                         + [f"read_file({text})"] + [f"write_file({text}/{name})" for name in WRITABLE]}
    return {"writable_roots": [text]}


def _load_json(body: bytes | None) -> dict:
    try:
        data = json.loads((body or b"").decode("utf-8-sig").strip() or "{}")
    except ValueError as exc:
        raise Manual("设置文件不是纯 JSON，为免弄坏没有改。") from exc
    if not isinstance(data, dict) or not isinstance(data.get("permissions", {}), dict):
        raise Manual("设置文件的结构不是预期的样子，没有改。")
    return data


def _dump_json(data: dict, before: bytes | None) -> bytes:
    indent = re.search(rb'\n([ \t]+)"', before or b"")
    return (json.dumps(data, ensure_ascii=False, indent=indent[1].decode() if indent else 2) + "\n").encode("utf-8")


def _json_grant(body, wanted):
    data, added = _load_json(body), {}
    permissions = data.get("permissions", {})
    for key, items in wanted.items():
        have = permissions.get(key, [])
        if not isinstance(have, list):
            raise Manual(f"permissions.{key} 不是列表，没有改。")
        if new := [item for item in items if item not in have]:
            permissions[key], added[key] = [*have, *new], new
    if not added:
        return body, {}
    data["permissions"] = permissions
    return _dump_json(data, body), added


def _json_revoke(body, added):
    data = _load_json(body)
    permissions, changed = data.get("permissions", {}), False
    for key, items in added.items():
        have = permissions.get(key, [])
        kept = [item for item in have if item not in items]
        if kept != have:
            changed = True
            if kept:
                permissions[key] = kept
            else:
                del permissions[key]
    if not changed:
        return body
    if not permissions:
        del data["permissions"]
    return _dump_json(data, body)


def _toml(body: bytes | None) -> tuple[str, dict]:
    try:
        text = (body or b"").decode("utf-8")
        return text, tomllib.loads(text.removeprefix("\ufeff"))
    except ValueError as exc:
        raise Manual("config.toml 读不出来，没有改。") from exc


def _checked(text: str, expected: dict) -> bytes:
    """A text edit is kept only when the file then means exactly what was intended."""
    try:
        if tomllib.loads(text.removeprefix("\ufeff")) == expected:
            return text.encode("utf-8")
    except ValueError:
        pass
    raise Manual("config.toml 的写法特殊，自动改不准，没有改。")


def _codex_grant(body, root_text):
    text, data = _toml(body)
    if data.get("sandbox_mode") == "danger-full-access":
        return body, {}
    if data.get("sandbox_mode") == "read-only":
        raise Manual("Codex 设的是只读沙盒（sandbox_mode = \"read-only\"）。要记卡得改成 workspace-write，这一项由你决定。")
    if "default_permissions" in data or "permissions" in data:
        raise Manual("Codex 用的是权限档案（permissions），请在当前档案里把工作库设为可写。")
    table = data.get("sandbox_workspace_write", {})
    roots = table.get("writable_roots", []) if isinstance(table, dict) else None
    if not isinstance(roots, list):
        raise Manual("sandbox_workspace_write 的结构不是预期的样子，没有改。")
    if root_text in roots:
        return body, {}
    expected = copy.deepcopy(data)
    expected.setdefault("sandbox_workspace_write", {})["writable_roots"] = [*roots, root_text]
    newline = "\r\n" if "\r\n" in text else "\n"
    value = json.dumps(root_text, ensure_ascii=False)
    header = re.search(r"^[ \t]*\[sandbox_workspace_write\][ \t]*(?:#[^\r\n]*)?\r?$", text, re.M)
    if "writable_roots" in table:
        opening = re.compile(r"^[ \t]*(?:sandbox_workspace_write\.)?writable_roots[ \t]*=[ \t]*\[", re.M)
        match = opening.search(text, header.end() if header else 0)
        if not match:
            raise Manual("config.toml 的写法特殊，自动改不准，没有改。")
        at = match.end()
        rest = text[at:].lstrip()
        text = text[:at] + value + ("" if rest.startswith("]") else ", ") + text[at:]
        expected["sandbox_workspace_write"]["writable_roots"] = [root_text, *roots]
    elif header:
        at = header.end()
        text = text[:at].removesuffix("\r") + newline + f"writable_roots = [{value}]" + newline + text[at:].removeprefix("\r").removeprefix("\n")
    else:
        separator = "" if not text else newline if text.endswith("\n") else newline * 2
        text = text + separator + f"[sandbox_workspace_write]{newline}writable_roots = [{value}]{newline}"
    return _checked(text, expected), {"writable_roots": [root_text]}


def _codex_revoke(body, added):
    text, data = _toml(body)
    ours = added.get("writable_roots", [])
    table = data.get("sandbox_workspace_write", {})
    roots = table.get("writable_roots", []) if isinstance(table, dict) else []
    if not any(item in roots for item in ours):
        return body
    expected = copy.deepcopy(data)
    expected["sandbox_workspace_write"]["writable_roots"] = [item for item in roots if item not in ours]
    for item in ours:
        value = re.escape(json.dumps(item, ensure_ascii=False))
        text = re.sub(value + r"[ \t]*(?:,[ \t]*)?", "", text, count=1)
    return _checked(text, expected)


def grant(client: str, body: bytes | None, root: Path) -> tuple[bytes | None, dict[str, list[str]]]:
    """New file content and only what was added, so that it can be taken back later."""
    wanted = grants(client, root)
    if client == "codex":
        return _codex_grant(body, wanted["writable_roots"][0])
    return _json_grant(body, wanted)


def revoke(client: str, body: bytes, added: dict[str, list[str]]) -> bytes:
    return _codex_revoke(body, added) if client == "codex" else _json_revoke(body, added)


def manual_text(client: str, root: Path) -> str:
    try:
        wanted = grants(client, root)
    except Manual:
        return ""
    if client == "codex":
        return "[sandbox_workspace_write]\nwritable_roots = " + json.dumps(wanted["writable_roots"], ensure_ascii=False)
    return json.dumps({"permissions": wanted}, ensure_ascii=False, indent=2)
