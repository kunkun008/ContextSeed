"""Reproduce the evidence from an untouched source release. No live library or remote required."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "tests/scenarios"
SUPPORT = {
    "01":"single_import bad_feed resolve", "02":"other_install", "03":"scope_hint resolve observation_is_not_a_cause",
    "04":"observation_is_not_a_cause", "05":"observation_is_not_a_cause", "06":"confirm",
    "07":"mixed_times repeated_revision history_labels delayed_statement other_install", "08":"public_and_specific_review", "09":"split_clues external_clue one_line",
    "10":"hold_handoff provenance_and_hold", "11":"project_no_match scope_hint public_and_specific_review",
    "12":"one_line provenance_and_hold", "13":"bad_feed typed_option", "14":"link_visibility external_clue one_line",
    "15":"onboarding_followup provenance_and_hold", "16":"retitle_guards parked_direct_update badge_is_not_authority hold_handoff",
    "17":"onboarding_followup local_entry_preserved readonly_settings_and_snapshot one_line",
    "18":"link_visibility retitle summary_only_revision old_next_hidden parked_direct_update stop_without_replacement typed_option", "19":"delta_reaudit archived_header_mismatch",
    "20":"duplicate_and_inbox", "21":"ready_for_plugin delta_reaudit hold_handoff",
    "22":"lookup_after_backfill backdated_retirement mixed_times project_no_match history_labels other_install trajectory observation_is_not_a_cause",
}


def require(condition, error):
    if not condition:
        raise RuntimeError(error)


def clean_env():
    env = {k:v for k,v in os.environ.items() if not k.startswith(("TM_", "GIT_"))}
    return dict(env, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")


def capture(dest, name, *argv):
    p = subprocess.run([sys.executable, *argv], cwd=ROOT, env=clean_env(),
                       text=True, encoding="utf8", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (dest / name).write_text(p.stdout, encoding="utf8")
    if p.returncode:
        print(p.stdout[-1000:], file=sys.stderr)
        raise SystemExit(p.returncode)
    return p.stdout


def run(out):
    units = capture(out, "units.log", "-m", "unittest", "discover", "-s", "tests", "-v")
    passed = re.findall(r"^(test_\w+) \(test_interview\.Interview\.\w+\) \.\.\. ok$", units, re.M)
    count = re.search(r"Ran (\d+) tests?", units)
    require(count and int(count[1]) == units.count(" ... ok\n") and units.rstrip().endswith('OK'),
            "有跳过、未执行或未识别的测试")
    require(units.count("(test_flow.Flow.") >= 19, "旧版回归缺失")
    for module, minimum in (("test_new_actor",1),("test_real_regression",8),("test_release",3)):
        require(units.count("("+module+".") >= minimum, module+" 实测回归缺失")
    print("命令测试", count[1], flush=True)
    with (SCENARIOS / "interview.tsv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    require([int(row["题号"]) for row in rows] == list(range(1,23)), "22 问矩阵缺失")
    for row in rows:
        methods = [row["程序测试"], *SUPPORT[row["题号"]].split()]
        row["methods"] = ["test_" + name for name in methods]
        require(set(row["methods"]).issubset(passed), "缺少项目测试 " + row["题号"])
    with tempfile.TemporaryDirectory() as t:
        log = capture(out, "rehearsal.log", "tests/rehearsal.py", "--out", str(Path(t)/"exercise"))
        field = Path(t)/"exercise/field"
        raw = (field/"review/results.json").read_bytes()
        results = json.loads(raw)
        require(len(results)==26 and all(r.get("passed") is True for r in results), "场景检查失败")
        require("合成演练完成" in log, "缺少恢复演练结果")
        (out / "field.json").write_bytes(raw)
    lines = ["# ContextSeed " + (ROOT/"VERSION").read_text().strip() + " · 可复查结果",
             "", f"{count[1]} 项命令测试及 26 项场景检查通过。206 张原卡加一项新待办完成合成演练。",
             "", "一条测试可支持多个问题。以下只证明程序行为，真实使用与人工判断需另附回件。",
             "", "## 逐题证据", ""]
    for r in rows:
        lines.extend([f"### {r['题号']}　{r['主题']}", "",
                      f"- 输入　{r['合成刺激']}", f"- 要求　{r['验收依据']}",
                      f"- 警惕　{r['失败反例']}", "- 已运行　" + "、".join(f"`{m}`" for m in r["methods"]),
                      f"- 人工复核　{r['人工复核']}", ""])
    lines.append("## 运行文件的 SHA-256\n")
    for f in sorted([ROOT/"VERSION", *ROOT.glob("tools/*.py"), *ROOT.glob("tests/*.py"),
                     *SCENARIOS.glob("*")]):
        if f.is_file():
            lines.append(f"- `{f.relative_to(ROOT).as_posix()}`　{hashlib.sha256(f.read_bytes()).hexdigest()}")
    (out / "evidence.md").write_text("\n".join(lines)+"\n", encoding="utf8")
    print("场景检查 26 项，22 问逐项映射完成，另见合成恢复日志。")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", required=True, type=Path, help="新的证据目录，不覆盖先前记录")
    args=cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    run(args.out.resolve())
