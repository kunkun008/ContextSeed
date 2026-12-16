"""8 个核心命令（new write status find brief claim flag archive）、setup、兼容别名。全部在临时目录跑。"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

from tmtestlib import TempRepo, REPO

STATE = ("- 目标：测试目标\n- 现状：已核对\n- 待验证假设：无\n- 阻碍：无\n- 下一步：继续测试\n"
         "- 关键限制：只在临时目录\n- 用户决定：只引用下层「用户决定」，不改写决定\n- 产物引用：无\n")


def text(path):
    return Path(path).read_text(encoding="utf-8")


def head_value(path, key):
    m = re.search(rf"^{key}: (.*)$", text(path), re.M)
    return m.group(1) if m else None


def section(path, name):
    m = re.search(rf"^### {name}\n(.*?)(?=^#{{1,3}} |\Z)", text(path), re.M | re.S) or \
        re.search(rf"^## {name}\n(.*?)(?=^## |\Z)", text(path), re.M | re.S)
    return m.group(1) if m else ""


def current(repo, tid):
    return next(p for p in repo.root.rglob("*.md") if f"\nid: {tid}\n" in text(p))


class WriteTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self)
        self.tid, self.path = self.repo.new("w")

    def w(self, *args, code=0, stdin=None):
        return self.repo.run("write", self.tid, *args, code=code, stdin=stdin)

    def test_progress_is_appended_never_overwritten(self):
        self.w("进展记录", "--as", "甲", "--evidence", "e1", "第一条进展")
        self.w("progress", "--as", "甲", "--evidence", "e2", "--verification", "已验证", "第二条进展")
        body = section(self.path, "进展记录")
        self.assertIn("第一条进展", body); self.assertIn("第二条进展", body)
        self.assertLess(body.index("第一条进展"), body.index("第二条进展"))
        recs = [json.loads(l.split(" ", 1)[1]) for l in body.splitlines() if l.startswith("- tm-log:")] or \
               [json.loads(l[l.index("{"):]) for l in body.splitlines() if "{" in l and "第" in l]
        self.assertEqual([r["author"] for r in recs], ["甲", "甲"])
        self.assertEqual(recs[1]["verification"], "已验证")
        self.assertEqual(recs[0]["verification"], "待验证")          # 默认

    def test_progress_needs_evidence_on_typed_card(self):
        r = self.w("进展记录", "--as", "甲", "没依据", code=1)
        self.assertIn("--evidence", r.stderr)
        self.assertNotIn("没依据", text(self.path))

    def test_decision_appends_with_time_signature_and_reason(self):
        self.w("用户决定", "--as", "甲", "--reason", "用户说先省钱", "先用免费版")
        self.w("decision", "--as", "甲", "--reason", "用户改主意", "--kind", "修改", "改用付费版")
        body = section(self.path, "用户决定")
        self.assertRegex(body, r"- \d{4}-\d\d-\d\d \d\d:\d\d｜新增｜先用免费版｜理由：用户说先省钱（甲 记录）")
        self.assertIn("｜修改｜改用付费版｜理由：用户改主意", body)
        self.assertLess(body.index("先用免费版"), body.index("改用付费版"))

    def test_decision_without_reason_rejected(self):
        before = text(self.path)
        for extra in ((), ("--reason", "  ")):
            r = self.w("用户决定", "--as", "甲", *extra, "没理由的决定", code=1)
            self.assertIn("--reason", r.stderr)
        self.assertEqual(text(self.path), before)

    def test_overwrite_sections_replace_whole(self):
        self.w("接手必读", "--as", "甲", "- 第一版必读")
        self.w("handover", "--as", "甲", "- 第二版必读")
        self.assertNotIn("第一版必读", text(self.path)); self.assertIn("第二版必读", text(self.path))
        self.w("当前状态", "--as", "甲", stdin=STATE)
        self.w("state", "--as", "甲", stdin=STATE.replace("已核对", "第二次核对"))
        self.assertNotIn("现状：已核对", text(self.path)); self.assertIn("现状：第二次核对", text(self.path))
        self.w("下一步", "--as", "甲", "换一个下一步")
        self.assertIn("换一个下一步", text(self.path))

    def test_append_sections_survive_overwrite_writes(self):
        self.w("进展记录", "--as", "甲", "--evidence", "e", "保留的进展")
        self.w("用户决定", "--as", "甲", "--reason", "r", "保留的决定")
        self.w("当前状态", "--as", "甲", stdin=STATE)
        self.w("接手必读", "--as", "甲", "- 新必读")
        self.assertIn("保留的进展", text(self.path)); self.assertIn("保留的决定", text(self.path))

    def test_source_fields(self):
        self.w("进展记录", "--as", "甲", "--evidence", "e", "--client", "Codex", "--session", "s-1", "--msg-id", "m-9", "带出处")
        rec = [json.loads(l[l.index("{"):]) for l in text(self.path).splitlines() if "带出处" in l][0]
        self.assertEqual((rec["source_client"], rec["source_session"], rec["source_message"]), ("Codex", "s-1", "m-9"))
        self.w("用户决定", "--as", "甲", "--reason", "r", "--client", "Claude Code", "--msg-id", "m-10", "带出处的决定")
        self.assertIn("出处：客户端 Claude Code，消息 m-10", text(self.path))
        r = self.w("接手必读", "--as", "甲", "--client", "x", "- 无", code=1)
        self.assertIn("出处字段", r.stderr)

    def test_unknown_section_and_check_and_reminders(self):
        r = self.w("不存在的节", "--as", "甲", "x", code=1)
        self.assertIn("英文别名", r.stderr)
        r = self.w("进展记录", "--as", "甲", "--evidence", "e", "检查结果")
        self.assertIn("已写", r.stdout); self.assertIn("追加", r.stdout)

    def test_stale_reminder_after_threshold(self):
        for i in range(4):
            r = self.w("进展记录", "--as", "甲", "--evidence", "e", f"进展{i}")
            self.assertNotIn("没更新", r.stderr)
        r = self.w("进展记录", "--as", "甲", "--evidence", "e", "第五条")
        self.assertIn("5 条进展", r.stderr)
        self.repo.run("brief", self.tid)
        self.assertIn("没更新", self.repo.run("brief", self.tid).stdout + self.repo.run("brief", self.tid).stderr)
        self.w("当前状态", "--as", "甲", stdin=STATE)                     # 更新后归零
        self.assertEqual(head_value(self.path, "logs_since_state"), "0")
        r = self.w("进展记录", "--as", "甲", "--evidence", "e", "更新之后")
        self.assertNotIn("没更新", r.stderr)

    def test_stale_reminder_by_hours(self):
        self.w("进展记录", "--as", "甲", "--evidence", "e", "第一条")
        t = text(self.path)
        self.path.write_text(re.sub(r"^state_updated: .*$", "state_updated: 2020-01-01 00:00", t, flags=re.M), encoding="utf-8")
        r = self.w("进展记录", "--as", "甲", "--evidence", "e", "隔了很久")
        self.assertIn("小时没更新", r.stderr)

    def test_non_owner_write_rejected_with_hint(self):
        r = self.w("进展记录", "--as", "乙", "--evidence", "e", "冒名", code=1)
        self.assertIn("tm.py flag", r.stderr); self.assertIn("tm.py claim", r.stderr)

    def test_old_format_card_plain_log(self):
        tid, path = self.repo.new("old", "--legacy-path")
        t = re.sub(r"^record_type: .*\n", "", text(path), flags=re.M)
        path.write_text(t, encoding="utf-8")
        self.repo.run("write", tid, "进展记录", "--as", "甲", "旧卡纯文字进展")
        self.assertRegex(text(path), r"- \d{4}-\d\d-\d\d \d\d:\d\d 甲：旧卡纯文字进展")


class StatusFindBriefTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self)
        self.tid, self.path = self.repo.new("s")

    def version(self):
        return self.repo.run("brief", self.tid).stdout.splitlines()[0].split()[1]

    def test_status_values_and_aliases(self):
        self.repo.run("status", self.tid, "--as", "甲", "--expect-version", self.version(), "status=waiting", "tags=nas,备份,nas")
        self.assertEqual(head_value(self.path, "status"), "等用户")
        self.assertEqual(head_value(self.path, "tags"), "nas,备份")
        self.repo.run("status", self.tid, "--as", "甲", "--expect-version", self.version(), "status=active")
        self.assertEqual(head_value(self.path, "status"), "进行中")
        for kv, msg in (("status=乱写", "status 只能是"), ("status=done", "archive"), ("tags=a b", "标签"),
                        ("color=red", "不能用 status 改"), ("title=", "标题不能为空"), ("novalue", "key=value")):
            r = self.repo.run("status", self.tid, "--as", "甲", "--expect-version", self.version(), kv, code=1)
            self.assertIn(msg, r.stderr, kv)

    def test_status_change_needs_version_on_typed_card(self):
        r = self.repo.run("status", self.tid, "--as", "甲", "status=waiting", code=1)
        self.assertIn("--expect-version", r.stderr)
        r = self.repo.run("status", self.tid, "--as", "甲", "--expect-version", "0" * 64, "status=waiting", code=1)
        self.assertIn("版本已变化", r.stderr)

    def test_status_owner_assign_blocks_old_owner(self):
        self.repo.run("status", self.tid, "--as", "甲", "owner=乙")
        self.assertEqual(head_value(self.path, "claimed_from"), "甲")
        r = self.repo.run("write", self.tid, "进展记录", "--as", "甲", "--evidence", "e", "x", code=1)
        self.assertIn("此卡已被 乙 接手", r.stderr)

    def test_find_merges_list_mine_where(self):
        other, _ = self.repo.new("route-check", owner="乙")
        self.assertIn(self.tid, self.repo.run("find").stdout)
        mine = self.repo.run("find", "--mine", "--as", "乙").stdout
        self.assertIn(other, mine); self.assertNotIn(self.tid, mine)
        self.assertIn(self.tid, self.repo.run("find", "--owner", "甲").stdout)
        self.assertIn(other, self.repo.run("find", "route").stdout)
        self.assertNotIn(self.tid, self.repo.run("find", "route").stdout)
        self.assertIn(other, self.repo.run("find", "--domain", "misc").stdout)
        self.assertNotIn("misc-", self.repo.run("find", "--domain", "net", code=None).stdout)

    def test_brief_json_equals_board(self):
        a = self.repo.run("brief", "--json", self.tid).stdout
        b = self.repo.run("brief", self.tid, "--json").stdout
        self.assertEqual(json.loads(a), json.loads(b))
        self.assertEqual(json.loads(self.repo.run("brief").stdout), json.loads(self.repo.run("brief", "--json").stdout))
        first = self.repo.run("brief", self.tid).stdout.splitlines()[0]
        self.assertTrue(first.startswith("state_version"), first)


class ClaimFlagTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self)
        self.tid, self.path = self.repo.new("c")

    def flags(self):
        p = self.repo.root / "待同步变更.md"
        return text(p) if p.exists() else ""

    def test_claim_without_handoff_then_old_owner_rejected(self):
        r = self.repo.run("claim", self.tid, "--as", "乙")
        self.assertIn("原负责人 甲", r.stdout)
        self.assertEqual(head_value(self.path, "owner"), "乙")
        self.assertEqual(head_value(self.path, "claimed_from"), "甲")
        self.assertEqual(head_value(self.path, "status"), "进行中")
        self.assertIn("由 乙 接手自 甲", text(self.path))
        self.assertIn(f"{self.tid} 已由 乙 接手自 甲", self.flags())
        before = text(self.path)
        for args in (("进展记录", "--evidence", "e", "原owner还想写"), ("当前状态",)):
            r = self.repo.run("write", self.tid, *args, "--as", "甲", code=1, stdin=STATE)
            self.assertIn("此卡已被 乙 接手，请 flag 或 claim", r.stderr)
        self.assertEqual(text(self.path), before)
        self.repo.run("write", self.tid, "进展记录", "--as", "乙", "--evidence", "e", "新owner能写")
        self.repo.run("claim", self.tid, "--as", "甲")                    # 原 owner 拿回来也可以
        self.assertEqual(head_value(self.path, "claimed_from"), "乙")
        self.repo.run("write", self.tid, "进展记录", "--as", "甲", "--evidence", "e", "拿回后能写")

    def test_claim_does_not_need_force_or_ready_status(self):
        self.repo.run("claim", self.tid, "--as", "乙", "--reason", "换软件接手")
        self.assertIn("换软件接手", text(self.path))
        r = self.repo.run("claim", self.tid, "--as", "乙")
        self.assertIn("没有改动", r.stdout)

    def test_claim_keeps_waiting_status_and_blocker(self):
        version = self.repo.run("brief", self.tid).stdout.splitlines()[0].split()[1]
        self.repo.run("status", self.tid, "--as", "甲", "--expect-version", version,
                      "status=等用户", "blocked_by=等原用户确认")
        self.repo.run("claim", self.tid, "--as", "乙")
        self.assertEqual(head_value(self.path, "owner"), "乙")
        self.assertEqual(head_value(self.path, "status"), "等用户")
        self.assertEqual(head_value(self.path, "blocked_by"), "等原用户确认")

    def test_claim_activates_ready_card(self):
        self.repo.run("write", self.tid, "当前状态", "--as", "甲", stdin=STATE)
        self.repo.run("write", self.tid, "接手必读", "--as", "甲", "无外部必读，顶部已足够")
        version = self.repo.run("brief", self.tid).stdout.splitlines()[0].split()[1]
        self.repo.run("status", self.tid, "--as", "甲", "--expect-version", version, "status=待接手")
        self.repo.run("claim", self.tid, "--as", "乙")
        self.assertEqual(head_value(self.path, "owner"), "乙")
        self.assertEqual(head_value(self.path, "status"), "进行中")

    def test_flag_reminds_owner(self):
        r = self.repo.run("flag", self.tid, "--as", "乙", "端口号已经改了")
        self.assertIn("已提醒 甲", r.stdout)
        self.assertRegex(self.flags(), rf"｜{self.tid}｜.*@甲 端口号已经改了")
        self.repo.run("flag", "--task", self.tid, "--as", "乙", "--kind", "建议更正", "第二条")
        self.assertIn("第二条", self.flags())
        self.assertIn("端口号已经改了", self.repo.run("brief", self.tid).stdout)
        self.repo.run("flag", "--as", "乙", code=2)


    def test_completed_standard_card_needs_no_decision(self):
        self.repo.run("write", self.tid, "当前状态", "--as", "甲",
                      stdin=STATE.replace("继续测试", "无"))
        self.repo.run("write", self.tid, "接手必读", "--as", "甲", "无外部必读")
        path = self.repo.run("archive", self.tid, "--as", "甲", "--result", "done").stdout.strip()
        self.assertEqual(section(path, "用户决定").count("｜"), 0)

    def test_incomplete_project_and_waiting_card_stay_active(self):
        self.repo.run("write", self.tid, "当前状态", "--as", "甲", stdin=STATE)
        self.repo.run("write", self.tid, "接手必读", "--as", "甲", "无外部必读")
        args = ("archive", self.tid, "--as", "甲", "--result", "done")
        before = text(self.path)
        self.assertIn("仍有下一步", self.repo.run(*args, code=1).stderr)
        self.assertEqual(text(self.path), before)
        self.repo.run("write", self.tid, "下一步", "--as", "甲", "无")
        self.repo.run("status", self.tid, "--as", "甲", "blocked_by=等验收")
        before = text(self.path)
        self.assertIn("仍有阻碍", self.repo.run(*args, code=1).stderr)
        self.assertEqual(text(self.path), before)

    def test_archive(self):
        light, lp = self.repo.new("lt", "--type", "light")
        self.repo.run("write", light, "当前状态", "--as", "甲", stdin="- 目标：小事\n- 现状：做完了\n- 下一步：无\n")
        out = self.repo.run("archive", light, "--as", "甲", "--result", "done").stdout
        self.assertIn("archive", Path(out).parts); self.assertFalse(lp.exists())
        r = self.repo.run("archive", self.tid, "--as", "甲", "--result", "done", code=1)
        self.assertIn("暂不能归档", r.stderr)
        self.repo.run("archive", self.tid, "--as", "甲", "--result", "cancelled")


class AliasAndHelpTest(unittest.TestCase):

    def test_section_and_status_aliases(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("tm", REPO / "tools/tm.py"); tm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tm)
        for alias, name in tm.SECTION_ALIASES.items():
            self.assertEqual(tm.section_name(alias), name); self.assertEqual(tm.section_name(alias.upper()), name)
        for alias, name in tm.STATUS_ALIASES.items():
            self.assertEqual(tm.status_name(alias), name)
        for name in tm.SECTION_ALIASES.values():
            self.assertEqual(tm.section_name(name), name)

    def test_each_section_alias_writes(self):
        repo = TempRepo(self)
        tid, path = repo.new("sa")
        for alias in ("next", "next-step", "handover", "must-read", "excluded", "ruled-out", "goal", "facts",
                      "hypotheses", "conclusion", "lessons"):
            repo.run("write", tid, alias, "--as", "甲", f"- 写{alias}")
        for alias in ("progress", "log"):
            repo.run("write", tid, alias, "--as", "甲", "--evidence", "e", f"写{alias}")
        for alias in ("decision", "decisions"):
            repo.run("write", tid, alias, "--as", "甲", "--reason", "r", f"写{alias}")
        t = text(path)
        for alias in ("must-read", "ruled-out", "lessons", "goal", "hypotheses", "conclusion", "next-step",
                      "progress", "log", "decision", "decisions"):
            self.assertIn(f"写{alias}", t, alias)
        for alias in ("handover", "excluded", "facts"):                    # 同一节后写的整节覆盖了先写的
            self.assertNotIn(f"写{alias}\n", t, alias)
        self.assertIn("- 目标：写goal", t)                                 # 写进当前状态的一行，去掉了列表符

    def test_help_lists_only_core_and_maintenance(self):
        r = subprocess.run([sys.executable, str(REPO / "tools/tm.py"), "-h"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0, r.stderr)
        listed = [match[1] for line in r.stdout.splitlines()
                  if (match := re.match(r"^ {4}([a-z][a-z-]+)(?:[ \t]|$)", line))]
        self.assertEqual(listed[:9], ["new", "write", "status", "find", "brief", "claim", "flag", "archive", "setup"])
        for old in ("log", "fill", "set", "decide", "field", "list", "mine", "where", "board", "handoff"):
            self.assertNotIn(old, listed)
        for cmd in ("new", "write", "status", "find", "brief", "claim", "flag", "archive", "setup"):
            h = subprocess.run([sys.executable, str(REPO / "tools/tm.py"), cmd, "-h"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(h.returncode, 0, cmd)


class SetupAndSyncTest(unittest.TestCase):
    def git(self, cwd, *args):
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")

    def test_setup_solo_mode_and_remote(self):
        repo = TempRepo(self, extra=("模板", ".gitignore"), git_mode="every")
        r = repo.run("setup", "--lang", "en", "--mode", "solo", "--name", "小明", "--yes")
        self.assertIn("mode=solo", r.stdout)
        cfg = json.loads(text(repo.root / ".tm-local.json"))
        self.assertEqual((cfg["lang"], cfg["mode"], cfg["name"]), ("en", "solo", "小明"))
        self.assertFalse((repo.root / ".git").exists())
        out = repo.run("new", "--domain", "misc", "--slug", "solo", "--title", "单聊").stdout   # --owner 可省
        tid = re.search(r"^id: (.+)$", text(out.strip().splitlines()[-1]), re.M).group(1)
        repo.run("write", tid, "进展记录", "--evidence", "e", "不带 --as")             # --as 可省
        self.assertIn('"author": "小明"', text(out.strip().splitlines()[-1]))
        r = repo.run("setup", "--remote", "https://user:secret@example.invalid/x.git", "--yes", code=1)
        self.assertNotIn("secret", text(repo.root / ".tm-local.json"))
        bare = repo.base / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        repo.run("setup", "--remote", str(bare), "--yes")
        self.assertTrue((repo.root / ".git").is_dir())
        self.assertNotIn(".tm-local.json", self.git(repo.root, "ls-files").stdout)
        self.assertEqual(self.git(repo.root, "remote", "get-url", "origin").stdout.strip(), str(bare))
        repo.run("setup", "--no-remote", "--yes")
        self.assertNotEqual(self.git(repo.root, "remote", "get-url", "origin").returncode, 0)
        self.assertIn('"mode": "solo"', repo.run("setup", "--show").stdout)

    def test_write_auto_sync_and_failure_reported(self):
        repo = TempRepo(self, extra=("模板", ".gitignore"), git_mode="every")
        repo.env.pop("TM_SYNC", None)
        self.git(repo.root, "init", "-q", "-b", "main")
        self.git(repo.root, "config", "user.name", "t"); self.git(repo.root, "config", "user.email", "t@example.invalid")
        self.git(repo.root, "add", "-A"); self.git(repo.root, "commit", "-qm", "base")
        r = repo.run("new", "--domain", "misc", "--slug", "nr", "--title", "无远端", "--owner", "甲")
        self.assertIn("没配远程", r.stderr)                                   # 没远端：提醒，退出 0
        tid = re.search(r"^id: (.+)$", text(r.stdout.strip().splitlines()[-1]), re.M).group(1)
        bare = repo.base / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
        self.git(repo.root, "remote", "add", "origin", str(bare))
        repo.run("write", tid, "进展记录", "--as", "甲", "--evidence", "e", "自动推上去")
        self.assertEqual(self.git(bare, "rev-parse", "main").stdout, self.git(repo.root, "rev-parse", "HEAD").stdout)
        self.git(repo.root, "remote", "set-url", "origin", str(repo.base / "nowhere.git"))
        r = repo.run("write", tid, "进展记录", "--as", "甲", "--evidence", "e", "推不上去", code=4)
        self.assertIn("失败", r.stderr)
        self.assertIn("推不上去", self.git(repo.root, "log", "-1", "-p").stdout)   # 本地提交保留
        r = repo.run("brief", tid)                                                     # 读命令：失败照样出本机数据
        self.assertIn("同步没成功", r.stderr); self.assertTrue(r.stdout.startswith("state_version"))


if __name__ == "__main__":
    unittest.main()
