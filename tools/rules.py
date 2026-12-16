"""Compile portable rule entry points and check onboarding evidence."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re


TARGETS = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
TRIAL_CHECKS = {"read_task", "record_observation", "handoff", "isolated_test"}
TEMPORARY = re.compile(r"^\s*#{1,6}\s*(?:临时排障|排障流水|临时操作记录)|^\s*\[\d{4}-\d{2}-\d{2} .*?\]",
                       re.MULTILINE)
SOUL_START = "<!-- managed-workspace-rules:start -->"
SOUL_END = "<!-- managed-workspace-rules:end -->"


def source(root):
    text = (root / "rules/core.md").read_text(encoding="utf-8").strip() + "\n"
    return hashlib.sha256(text.encode()).hexdigest()[:16], text


def render(root):
    version, text = source(root)
    header = f"<!-- 由 tools/rules.py 生成 · rules_version={version} -->\n\n"
    entry = ("# agent-work 入口\n\n"
             "开工读取同目录的 `AGENTS.md`。\n"
             "任务命令用法查 `python3 tools/tm.py -h`。\n")
    # Published packages carry VERSION and use only the three client entry files.
    targets = TARGETS if (root / "VERSION").is_file() else (*TARGETS, "对话启动器.md")
    return {target: header + (entry if target in ("CLAUDE.md", "GEMINI.md") else text)
            for target in targets}


def soul_diff(current, version):
    pattern = re.compile(re.escape(SOUL_START) + ".*?" + re.escape(SOUL_END), re.S)
    block = (f"{SOUL_START}\nrules_version: {version}\n"
             "岗位：<bot名>。在 <仓库路径> 用 python3 tools/tm.py agent-doc <bot名> 定位正文。\n"
             "本会话首次处理岗位任务、上下文丢失或得知规则变更时才读；上下文已有适用正文则沿用。\n"
             + SOUL_END)
    matches = list(pattern.finditer(current))
    if len(matches) > 1 or current.count(SOUL_START) != len(matches) or current.count(SOUL_END) != len(matches):
        raise ValueError("受管片段标记不完整或重复")
    proposed = pattern.sub(lambda _: block, current) if matches else current.rstrip() + "\n\n" + block + "\n"
    return "".join(difflib.unified_diff(current.splitlines(True), proposed.splitlines(True),
                                       fromfile="SOUL.md", tofile="SOUL.md.preview"))


def graduation(record):
    if record.get("phase") != "trial":
        return ["登记必须处于 trial 阶段"]
    evidence = record.get("evidence")
    if not isinstance(evidence, dict):
        return sorted(TRIAL_CHECKS)
    issues = [key for key in sorted(TRIAL_CHECKS)
              if not isinstance(evidence.get(key), str) or not evidence[key].strip()]
    if not record.get("owner_approval"):
        issues.append("owner_approval")
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="operation", required=True)
    compile_parser = sub.add_parser("compile")
    compile_parser.add_argument("--check", action="store_true")
    reload_parser = sub.add_parser("reload")
    reload_parser.add_argument("--seen")
    reload_parser.add_argument("--reason", choices=("regular", "first", "handoff", "compaction"), default="regular")
    soul = sub.add_parser("soul-preview")
    soul.add_argument("path", type=Path)
    lint = sub.add_parser("check-agent")
    lint.add_argument("path", type=Path)
    trial = sub.add_parser("check-trial")
    trial.add_argument("path", type=Path)
    args = parser.parse_args()
    version, _ = source(args.root)
    if args.operation == "compile":
        for name, text in render(args.root).items():
            path = args.root / name
            if args.check:
                if not path.is_file() or path.read_text(encoding="utf-8") != text:
                    raise SystemExit(f"{name} 与规则源不一致")
            else:
                path.write_text(text, encoding="utf-8")
    elif args.operation == "reload":
        print(json.dumps({"rules_version": version,
                          "reload": args.seen != version or args.reason != "regular"}))
    elif args.operation == "soul-preview":
        print(soul_diff(args.path.read_text(encoding="utf-8"), version), end="")
    elif args.operation == "check-agent":
        if TEMPORARY.search(args.path.read_text(encoding="utf-8")):
            raise SystemExit("AGENT.md 含临时排障片段，请移至任务卡或实体页")
    elif args.operation == "check-trial":
        issues = graduation(json.loads(args.path.read_text(encoding="utf-8")))
        if issues:
            raise SystemExit("试用期验收缺项：" + "、".join(issues))


if __name__ == "__main__":
    main()
