#!/usr/bin/env python3
"""tm.py — 任务工作记忆小工具（2026-10-31 部署；2026-11-02 按领域分目录；2026-11-03 任务移到 memory/，加 agents/）。
只用标准库，零模型调用。

目录约定（ROOT 默认是本文件上一级目录，可用环境变量 TM_ROOT 覆盖）：
  memory/<领域>/active/<文件名>.md            进行中任务，一任务一文件（领域 = pc/net/oas…，第一个任务出现时自动建目录）
  memory/<领域>/archive/<YYYY-MM>/<文件名>.md 已归档
  memory/<领域>/INDEX.md                  本领域索引（进行中 + 30 天内归档），脚本生成，禁止手改
  agents/<短名>/AGENT.md|PROMPT.md|config.yaml  每个 bot 的职责说明 / 导出的 bot 描述 / 声明性配置
  INDEX.md                         全局索引（所有领域），脚本生成，禁止手改；只在跨领域交接、知识库汇总时读
  待同步变更.md              重要变更收件箱（只追加）
  同步游标.txt               记录助手已汇总到的 git 提交 ID（汇总成功后才推进）
  审计.log                   每次写入一行：时间、动作、任务、--as、原 owner、备注（留痕，只追加）

核心命令（2026-12-08 精简为 8 个；文档只讲这些）：
  new      --domain pc --slug bsod --title 标题 --owner BOT [--type light] [--kb …] [--workdir …]   建卡
  write    ID 小节 "内容" --as BOT       写任意小节，追加还是覆盖由小节决定：
           进展记录 progress / 用户决定 decision 只追加（自动时间、署名；决定必须 --reason；可选出处 --client --session --msg-id）；
           当前状态 state / 下一步 next / 接手必读 handover 及其余小节整节覆盖。
           写完自动：检查（新增格式错误就拒写）→ 提交 → sync（失败退出码 4，不静默）。
           「当前状态」「下一步」超过 STALE_LOGS(5) 条进展、或有进展且超过 STALE_HOURS(24) 小时没更新，记进展时提醒。
  status   ID key=value … --as BOT       改头部字段（status owner tags next blocked_by kb workdir title host），值会校验；
           类型化卡改 status 要 --expect-version；status 认英文别名 active|waiting|ready
  find     [关键词…] [--mine --as BOT] [--owner BOT] [--domain 领域] [--archived|--all] [--body]   合并了 list / mine / where
  brief    [ID] [--json] [--all]         第一行 state_version，再输出提醒、当前状态、接手必读；不给 ID 或 --json = 看板（原 board）
  claim    ID --as BOT [--reason 原因]   直接接手：owner 改成自己、状态进行中、记「由 A 接手自 B」并 flag B；
           之后 B 再写会被拒（「此卡已被 A 接手，请 flag 或 claim」）
  flag     [ID] "内容" --as BOT [--kind …]   非 owner 提醒 owner（默认 kind 提醒），写进 待同步变更.md
  archive  ID --as BOT --result done|cancelled|merged
首次使用：setup [--lang zh|en] [--ai-root 路径] [--remote 地址|--no-remote] [--mode bot|solo] [--name 名字]（写 .tm-local.json，不进 git）

维护命令：
  check    [--task ID] [--strict]  检查：敏感信息、坏文件、同一 ID 多份、domain 与目录不符、非 tm.py 的提交、过期任务等；有错 1，--strict 有警告也 1
  sync     先拉后推（fetch → rebase → push，推送被拒再拉一次重试；冲突先 rebase --abort 再报错；不强推）
  index / commit [--as BOT] [路径…] / repair ID / move ID --to 领域 --reason … / path ID / upgrade ID / agent-doc 短名
  TM_AUTOSYNC=1 时维护命令写入后也自动 sync；TM_SYNC=0 关掉核心命令的自动同步（测试用）。

任务 ID 不随 move 改：ID 前缀是开工时的领域，以后只是名字；任务实际所在领域以目录和头部 domain 为准。
查找任务：在 memory/ 下所有领域目录里按 ID 找（ID 前缀只是开工时的领域）。

提交方式（TM_GIT_MODE，2026-11-10 起默认 every）：
  every 每次写入都提交（默认；精确提交，只提交本次写过的文件）
  key   只在 new / claim / archive / repair / move / flag / 用户决定 / 改 status / 改 owner / commit 时提交；
        其他 write、普通 status 只落盘，靠之后的关键动作或 `tm.py commit` 一起提交
  off   不提交
精确提交（2026-11-10 用户批准）：只 git add / git commit 本次命令写过的路径（git commit -- <路径>），别人没提交的改动、
别人已暂存的内容都不碰；审计.log、INDEX.md 是公共文件，本次改过就一起提交。
提交前扫描本次要提交路径里 .md/.txt/.log/.yaml 和 agents/ skills/ 下脚本（.sh/.py/.ps1）的新增行，命中凭据规则就不提交，
只撤销本次路径的暂存（文件已写入，退出码 3）。
脚本里 $VAR、"$VAR" 这类运行时读取的值不算凭据。
退出码：0 成功；1 拒绝/出错（文件没改）；3 文件已写入但 git 提交失败（按提示跑 tm.py commit）；
        4 sync 失败（本地提交都还在，没推上去；按提示处理后再 tm.py sync）。
Windows：没有 fcntl 时用 msvcrt 加锁；写文件固定用 LF 换行、git 输出按 UTF-8 读，避免换行和中文乱码。
敏感规则（2026-11-02 用户决定）：允许普通 IP、端口、域名；禁止密码、Token、私钥、Cookie、API key、Bearer、证件号、卡号。
bot 改名：agents/<短名>/config.yaml 写 former_names: [旧名]，旧任务的 owner 不用改，--as 新名也认。
owner 是软约束：所有 bot 用同一个系统用户，--as 由调用方自报，脚本无法验证身份；靠审计.log、提交信息和 check 事后发现。
"""
import argparse, datetime as dt, hashlib, json, ntpath, os, re, shutil, subprocess, sys, tempfile, unicodedata
try: import fcntl            # Linux / macOS
except ImportError:          # Windows
    fcntl = None; import msvcrt
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import uuid4

ROOT = Path(os.environ.get("TM_ROOT", Path(__file__).resolve().parent.parent))
LOCK = ROOT / ".tm.lock"
CURSOR = ROOT / "同步游标.txt"
AUDIT = ROOT / "审计.log"
MEM = ROOT / "memory"          # 2026-11-03 起任务都在 memory/<领域>/ 下
AGENTS_DIR = ROOT / "agents"
COMMON_AGENT = AGENTS_DIR / "COMMON.md"   # agents/<短名>/AGENT.md 缺失时的公共岗位说明
# 卡片路径以「<AI根目录>/...」保存，读取时按本机设置展开。
AI_ROOT_TOKEN = "<AI根目录>"
# 本机设置（tm.py setup 写，不进 git）：语言、AI 根目录、bot/单聊模式、单聊时的默认身份
LOCAL_CONFIG = ROOT / ".tm-local.json"
PUBLIC_TEMPLATE = ROOT / ".export-public"
def read_local_config():
    try: data = json.loads(LOCAL_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
    return data if isinstance(data, dict) else {}
CONFIG = read_local_config()
AI_ROOT = Path(os.environ.get("TM_AI_ROOT") or CONFIG.get("ai_root") or ROOT.resolve().parent)
# 旧路径别名按较长的前缀优先匹配。
LEGACY_ROOTS = (("/workspace/agent-work", "ai_agent_work"), ("/workspace/knowledge-base", "ai_knowledge_base"),
                ("/workspace", ""), ("/srv/ai-root", ""))
PATH_FIELDS = ("workdir", "kb")
PROFILES = Path(os.environ.get("TM_PROFILES", "/home/user/agent-profiles"))  # 岗位配置源，只读
PROMPT_HEAD = "（由 tm.py agents export 从岗位配置导出，勿手改；导出时间 {}）"
DOMAINS = {"pc": "电脑", "net": "网络与NAS", "server": "服务器", "oas": "自动化脚本",
           "game": "游戏开发", "video": "视频", "class": "小课", "kb": "知识库与AI体系",
           "crystal": "业务", "misc": "其他"}
SECTIONS = ["目标与完成标准", "当前状态", "下一步", "已确认事实", "推测与待验证",
            "已排除", "用户决定", "接手必读", "进展记录"]
EXTRA_SECTIONS = ["结论", "可复用经验"]
NO_SET = {"用户决定"}  # 只能用 decide 追加
FIELD_STATUS = ("进行中", "等用户", "待接手")  # field 能设的状态；已完成/已取消/已合并只能 archive
FLAG_KINDS = ["提醒", "接手", "撤回决定", "改决定", "完成", "取消", "硬截止", "新约束", "建议更正"]
# 英文别名（中文为准：卡里永远写中文；命令行两种都认，大小写不敏感）
SECTION_ALIASES = {"state": "当前状态", "status-section": "当前状态", "next": "下一步", "next-step": "下一步",
                   "handover": "接手必读", "must-read": "接手必读", "progress": "进展记录", "log": "进展记录",
                   "decision": "用户决定", "decisions": "用户决定", "excluded": "已排除", "ruled-out": "已排除",
                   "goal": "目标与完成标准", "facts": "已确认事实", "hypotheses": "推测与待验证",
                   "conclusion": "结论", "lessons": "可复用经验"}
STATUS_ALIASES = {"active": "进行中", "in-progress": "进行中", "waiting": "等用户", "waiting-user": "等用户",
                  "ready": "待接手", "handoff": "待接手", "done": "已完成", "cancelled": "已取消", "canceled": "已取消",
                  "merged": "已合并"}
APPEND_SECTIONS = ("进展记录", "用户决定")            # write 只追加（带时间、署名）
# 「当前状态」「下一步」多久没更新就在 write 进展时提醒（文档：tools/tm.py速查手册.md）
STALE_LOGS = 5        # 上次更新「当前状态/下一步」后又记了 5 条进展
STALE_HOURS = 24      # 或距上次更新已满 24 小时（且这期间至少记过 1 条进展）
# tm.py 自己产生的提交信息的第一个词；check 用它找手动提交
TM_VERBS = {"new", "write", "status", "setup", "log", "set", "fill", "field", "decide", "handoff", "claim", "archive", "repair",
            "commit", "index", "flag", "cursor", "move", "agents", "migrate", "verify-migration", "rename-display", "upgrade", "observe", "entity-sync", "migrate-paths"}
# 敏感信息粗筛（2026-11-02 起允许普通 IP/端口/域名，只拦凭据和证件）
SENSITIVE = [
    ("私钥", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("Cookie", re.compile(r"(?im)\b(?:set-)?cookie\s*[:=：]\s*\S+")),
    ("Bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}")),
    ("Authorization", re.compile(r"(?i)\bauthorization\s*[:=]\s*\S+")),
    ("API key", re.compile(r"\bsk-[A-Za-z0-9_-]{12,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("密码/密钥赋值", re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?key)\s*[:=：]\s*\S+")),
    ("Token 赋值", re.compile(r"(?i)\b(?:access_|refresh_|auth_|oauth_)?token\s*[:=]\s*\S{6,}")),
    ("中文密码", re.compile(r"(?:密码|口令|密钥)\s*[:：=]\s*[^\s，。、（(]{3,}")),
    ("证件号", re.compile(r"\b\d{17}[\dXx]\b")),
    ("卡号", re.compile(r"\b\d{16,19}\b")),
]
NOW = lambda: dt.datetime.now().strftime("%Y-%m-%d %H:%M")
# 2026-11-10 D4：精确提交修好后默认 every（每次写入都提交）；key / off 保留作手动选项
GIT_MODE = os.environ.get("TM_GIT_MODE", "key" if os.environ.get("TM_GIT") == "key" else
                          "off" if os.environ.get("TM_GIT") in ("0", "off") else "every")

# git 里任务文件的位置：memory/ + 2026-11-03 之前的根目录领域目录 + 2026-11-02 之前的旧平铺目录（看历史用）
TASK_PATHSPEC = ["memory", *DOMAINS, "active", "archive"]
TASK_FILE = re.compile(r"^(?:memory/)?(?:[a-z]+/)?(?:active/[^/]+|archive/[^/]+/[^/]+)\.md$")

class GitFail(Exception): pass

TOUCHED = set()   # 本次命令写过/删过/改名过的路径；精确提交只提交这些

def mark(*paths):
    for x in paths: TOUCHED.add(Path(x))

def die(msg, code=1):
    print(msg, file=sys.stderr); sys.exit(code)

@contextmanager
def locked():
    ROOT.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a+") as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
            try: yield
            finally: fcntl.flock(f, fcntl.LOCK_UN)
        else:
            f.seek(0)
            while True:   # msvcrt.LK_LOCK 只重试 10 秒，这里一直等
                try: msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1); break
                except OSError: pass
            try: yield
            finally: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

def atomic_write(path: Path, text: str):
    """写临时文件 → fsync → chmod 644 → os.replace。失败时删掉临时文件、原文件不变。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".md")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
        mark(path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise

def normalize_text(text):
    return text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def normalize_card_text(text):
    if "\r" not in text:
        return text.removeprefix("\ufeff")
    # Archived snapshots hash the original bytes, including any stored line endings.
    match = re.search(r"(?m)^<!-- tm-history-start [^\r\n]* -->\r?\n", text)
    if match:
        end = re.search(r"(?m)^<!-- tm-history-end -->(?=\r?$)", text[match.end():])
        if end:
            stop = match.end() + end.start()
            return normalize_text(text[:match.end()]) + text[match.end():stop] + normalize_text(text[stop:])
    return normalize_text(text)


def parse(text, name="文件"):
    text = normalize_card_text(text)
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m: raise ValueError(f"{name} 缺少头部 --- 块")
    head = dict(l.split(":", 1) for l in m.group(1).splitlines() if ":" in l)
    head = {k.strip(): v.strip() for k, v in head.items()}
    return head, m.group(2)

def load(p):
    try: return parse(p.read_bytes().decode("utf-8"), p.name)
    except ValueError as e: die(f"{e}，请先修好这个文件（tm.py check 可列出所有坏文件）")

def dump(head, body):
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in head.items()) + "\n---\n" + body

def domain_dirs():
    """已存在的领域目录 memory/<代号>/（只认 DOMAINS 里的代号）。"""
    return [MEM / d for d in DOMAINS if (MEM / d).is_dir()]

def dom_of(p):
    """任务文件所在领域 = memory/ 下第一级目录名。"""
    return p.relative_to(MEM).parts[0]

TASK_ID = re.compile(r"[a-z]+-20\d{6}-[a-z0-9][a-z0-9-]*")


def identity(path):
    try:
        head, _ = parse(path.read_text(encoding="utf-8"), path.name)
        tid = head.get("id", "")
        return tid if TASK_ID.fullmatch(tid) else ""
    except (ValueError, OSError):
        return path.stem if TASK_ID.fullmatch(path.stem) else ""


def active_copies(tid):
    return [path for path in task_files("active") if tid and identity(path) == tid]


def archived_copies(tid):
    return [path for path in task_files("archive") if tid and identity(path) == tid]


def all_copies(tid):
    return active_copies(tid) + archived_copies(tid)


def resolve_id(value):
    if TASK_ID.fullmatch(value):
        return value
    normal = value.replace("\\", "/").removeprefix("./")
    matches = set()
    for kind in ("active", "archive"):
        for path in task_files(kind):
            try:
                head, _ = parse(path.read_text(encoding="utf-8"), path.name)
            except (ValueError, OSError):
                continue
            tid = head.get("id", "")
            if not TASK_ID.fullmatch(tid):
                continue
            aliases = {path.name, path.stem, path.relative_to(ROOT).as_posix(),
                       path.as_posix(), tid + ".md",
                       (path.parent / (tid + ".md")).relative_to(ROOT).as_posix()}
            if normal in aliases:
                matches.add(tid)
    if len(matches) > 1:
        die(f"任务路径或别名不唯一，请使用 ID：{'、'.join(sorted(matches))}")
    return next(iter(matches), value)


def task_display_name(tid, title, lang=None):
    domain, start, slug = tid.split("-", 2)
    if lang == "en":
        return f"{start}-{domain}-{slug}.md"
    short = re.sub(r"[^\w\u3400-\u9fff-]+", "-", unicodedata.normalize("NFC", title))
    short = short.strip("-_")[:32] or slug[:32]
    return f"{start}-{domain}-{short}.md"


def find(tid):
    """按 ID 找唯一的进行中文件：先看 ID 前缀那个领域，找不到再搜全部领域；有多份就拒绝。"""
    acts, arcs = active_copies(tid), archived_copies(tid)
    if len(acts) + len(arcs) > 1 and acts:
        die(f"{tid} 有多份（{'、'.join(str(c.relative_to(ROOT)) for c in acts + arcs)}），"
            f"先跑 tm.py repair {tid} --as <bot名>（或 tm.py check 看详情）")
    if not acts:
        die(f"找不到进行中任务 {tid}" + (f"（已归档：{arcs[0].relative_to(ROOT)}）" if arcs else ""))
    return acts[0]

def aliases(who):
    """who 和它在 agents/*/config.yaml 里的 bot_name、former_names（曾用名）。读不了的配置跳过。"""
    for n in agent_names():
        try: cfg = read_config(n)
        except (ValueError, OSError): continue
        names = {str(cfg.get("bot_name", ""))} | {str(x) for x in as_list(cfg.get("former_names"))}
        if who in names: return names - {""}
    return {who}

def guard(head, who):
    owner = head.get("owner", "")
    if owner and owner != who and owner in aliases(who): return f"owner 是曾用名 {owner}"
    if owner and owner != who:
        tid = head.get("id", "<卡>")
        taken = head.get("claimed_from", "")
        if taken and (taken == who or taken in aliases(who)):
            die(f"此卡已被 {owner} 接手，请 flag 或 claim：提醒对方用 tm.py flag {tid} --as {who} \"…\"；"
                f"确实要拿回来用 tm.py claim {tid} --as {who}。")
        die(f"任务 owner 是 {owner}，你是 {who}。要提醒对方用 tm.py flag {tid} --as {who} \"…\"；"
            f"要接手直接 tm.py claim {tid} --as {who}（不用等对方交出）。")
    return "owner 为空" if not owner else ""

V2_MARKER = "<!-- task-format-v2 -->"

# 任务卡格式 v1（冻结，2026-12-08；文档 rules/schema-v1.md，两边由 tests/test_schema_v1.py 对齐）。
# 以后只允许往 SCHEMA_V1_OPTIONAL 新增可选字段；必填字段和固定节不改。
SCHEMA_V1_REQUIRED = ("id", "title", "domain", "owner", "status", "host", "created", "updated",
                      "updated_by", "next", "blocked_by", "kb", "workdir")
SCHEMA_V1_OPTIONAL = ("closed", "record_type", "state_version", "task_format", "migration_status", "migration_schema",
                      "tags", "claimed_from", "state_updated", "logs_since_state")
SCHEMA_V1_ENUMS = {"status": ("进行中", "等用户", "待接手", "已完成", "已取消", "已合并"),
                   "record_type": ("standard", "light"), "migration_status": ("pending", "verified")}
SCHEMA_V1_SECTIONS = {"standard": ((2, "当前状态"), (2, "过程记录"), (3, "已排除"), (3, "用户决定"), (3, "接手必读"), (3, "进展记录")),
                      "light": ((2, "当前状态"), (2, "过程记录"), (3, "进展记录"))}

def schema_problems(head, body, archived=False):
    """按 rules/schema-v1.md 校验一张卡，返回 (错误列表, 警告列表)。"""
    errors, warnings = [], []
    missing = [k for k in SCHEMA_V1_REQUIRED if k not in head]
    if missing: errors.append("缺必填字段 " + "、".join(missing))
    for k, allowed in SCHEMA_V1_ENUMS.items():
        if k in head and head[k] not in allowed: errors.append(f"{k}={head[k]} 不在 v1 取值内（{'|'.join(allowed)}）")
    if "id" in head and not TASK_ID.fullmatch(head["id"]): errors.append(f"id 格式不对：{head['id']}")
    extra = [k for k in head if k not in SCHEMA_V1_REQUIRED + SCHEMA_V1_OPTIONAL]
    if extra: warnings.append("未登记的头部字段（v1 只允许新增可选字段，先写进 rules/schema-v1.md）：" + "、".join(extra))
    if V2_MARKER not in body:
        if not archived: warnings.append("旧格式卡（无 task-format-v2 标记），只校验了头部")
        return errors, warnings
    want = SCHEMA_V1_SECTIONS["light" if head.get("record_type") == "light" else "standard"]
    have = [(level, name) for _, _, level, name in live_headings(body)]
    pos = -1
    for sec in want:
        try: pos = have.index(sec, pos + 1)
        except ValueError:
            errors.append(f"缺固定节或顺序不对：{'#' * sec[0]} {sec[1]}"); break
    return errors, warnings
DETAIL_SECTIONS = ("已排除", "用户决定", "接手必读", "进展记录")
MIGRATION_WARNING = "未核对 — 接续前必须读「迁移前旧内容」"
HISTORY_START = "<!-- tm-history-start "
HISTORY_END = "<!-- tm-history-end -->"


def history_snapshot(body):
    m = re.search(r"^<!-- tm-history-start sha256=([0-9a-f]{64}) bytes=(\d+) -->\r?\n", body, re.M)
    if not m: return None
    end_match = re.search(r"^<!-- tm-history-end -->\r?$", body[m.end():], re.M)
    stop = m.end() + end_match.start() if end_match else -1
    if stop < 0: die("历史快照缺少结束标记")
    indented = body[m.end():stop]
    lines = indented.splitlines(keepends=True)
    if any(not line.startswith("    ") for line in lines): die("历史快照缩进损坏")
    restored = "".join(line[4:] for line in lines)
    size = int(m.group(2))
    raw = restored.encode("utf-8")[:size]
    if hashlib.sha256(raw).hexdigest() == m.group(1):
        return raw
    # Also accept a checkout or editor that converted every line ending.
    normalized = restored.replace("\r\n", "\n").replace("\r", "\n")
    for candidate in (normalized, normalized.replace("\n", "\r\n"), normalized.replace("\n", "\r")):
        raw = candidate.encode("utf-8")[:size]
        if hashlib.sha256(raw).hexdigest() == m.group(1):
            return raw
    die("历史快照完整性校验失败")




def live_headings(body):
    # Markdown fences and historical payloads are not live task sections.
    result = []; pos = 0; fence = None; in_history = False
    for line in body.splitlines(keepends=True):
        if line.startswith(HISTORY_START): in_history = True
        elif line.startswith(HISTORY_END): in_history = False
        elif not in_history:
            fm = re.match(r"^(`{3,}|~{3,})", line)
            if fm:
                token = fm.group(1)
                if fence is None: fence = token
                elif token[0] == fence[0] and len(token) >= len(fence): fence = None
            elif fence is None:
                hm = re.match(r"^(#{2,3}) (.+?)\r?\n?$", line)
                if hm: result.append((pos, pos + len(line), len(hm.group(1)), hm.group(2)))
        pos += len(line)
    return result


def section_bounds(body, name):
    hs = live_headings(body)
    matches = [(i, h) for i, h in enumerate(hs) if h[3] == name and (name != "当前状态" or h[2] == 2)]
    if not matches: return None
    i, h = matches[0]
    # A detailed section ends at the next live heading; state ends at process.
    end = hs[i + 1][0] if i + 1 < len(hs) else len(body)
    return h[0], h[1], end


def section_text(body, name):
    bounds = section_bounds(body, name)
    return body[bounds[1]:bounds[2]].strip() if bounds else ""


def replace_section(body, name, content):
    if name == "迁移前旧内容": die("历史快照只读，不能用 tm.py write 修改")
    bounds = section_bounds(body, name)
    if bounds:
        _, begin, end = bounds
        return body[:begin] + content.strip() + "\n\n" + body[end:]
    level = "###" if "\n## 过程记录\n" in body and name != "当前状态" else "##"
    added = f"\n\n{level} {name}\n{content.strip()}\n"
    at = body.find("\n### 迁移前旧内容\n")
    return body[:at].rstrip() + added + body[at:] if at >= 0 else body.rstrip() + added


def append_section(body, name, line, drop_placeholder=False):
    old = section_text(body, name)
    if drop_placeholder: old = re.sub(r"(?m)^- （待填）\n?", "", old)
    return replace_section(body, name, old.rstrip() + ("\n" if old.strip() else "") + line)


def state_value(body, label):
    state = section_text(body, "当前状态")
    m = re.search(rf"^- {re.escape(label)}[：:]\s*(.*?)(?=^- |\Z)", state, re.M | re.S)
    return m.group(1).strip() if m else ""


def set_state_value(body, label, content):
    state = section_text(body, "当前状态")
    pat = re.compile(rf"^- {re.escape(label)}[：:][^\n]*(?:\n(?!- ).*)*", re.M)
    value = content.strip()
    replacement = "- " + label + "：" + value.replace("\n", "\n  ")
    state = pat.sub(lambda _: replacement, state, count=1) if pat.search(state) else state.rstrip() + "\n" + replacement
    return replace_section(body, "当前状态", state)


def set_task_section(body, name, content):
    if V2_MARKER not in body:
        return replace_section(body, name, content)
    # Old callers remain valid, but never recreate duplicate lower sections.
    labels = {"目标与完成标准": "目标", "下一步": "下一步", "已确认事实": "现状", "推测与待验证": "待验证假设", "结论": "现状"}
    if name in labels:
        value = content.strip()
        if name == "下一步":
            lines = [x.strip() for x in value.splitlines() if x.strip()]
            value = "\n".join(re.sub(r"^(?:[-*]|\d+[.、)])\s*", "", x) for x in lines)
            if not lines or "（待填" in lines[0]: return body
        return set_state_value(body, labels[name], value)
    if name == "可复用经验":
        return append_section(body, "已排除", content.strip())
    return replace_section(body, name, content)


def sync_state_next(head, body):
    if V2_MARKER in body:
        value = state_value(body, "下一步").splitlines()
        if value and value[0].strip() and "（待填" not in value[0]:
            head["next"] = value[0].strip()[:60].rstrip()


VERIFY_CHECKLIST = "核对清单：目标；关键事实及出处（包括计数/实测证据及复核结论）；当前有效限制/审批；全部假设及替代解释、全部待验证假设；下一步完整细节与每个条件分支（如A/B/C）的后续步骤；全部待用户决定；产物位置；排除项归位；用户决定只放原话并附出处，AI总结不能冒充原话。冲突交owner核实，不自动改事实。"
















def cmd_path(a):
    """只读：输出某卡 workdir/kb 在本机的绝对路径（<AI根目录> 和旧 /workspace 写法都能解析）。"""
    copies = all_copies(a.id)
    if not copies: die("找不到任务 " + a.id)
    head, _ = load(copies[0])
    v = head.get(a.field, "")
    if not v or v == "无": die(f"{a.id} 没有 {a.field}")
    print(expand_path(v))

def required_items(required):
    for line in required.splitlines():
        item = re.sub(r"^\s*(?:[-*] |\d+[.、]\s*)", "", line).strip()
        if item and not re.match(r"^(?:按需|参考|可选)(?:[：:]|\s)", item):
            yield item


def brief_constraints(domain, kb, required):
    path = MEM / domain / "ENTITY_CONSTRAINTS.md"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8-sig")
    location = path.relative_to(ROOT).as_posix()
    paths = {kb}
    for item in required_items(required):
        for inline, link in re.findall(r"`([^`]+)`|\]\(([^)]+)\)", item):
            paths.add(inline or link)
    def reference_path(ref):
        return (portable_path(ref).replace("\\", "/").removeprefix(AI_ROOT_TOKEN + "/ai_knowledge_base/")
                .removeprefix("ai_knowledge_base/").removeprefix("./"))

    paths = {reference_path(ref) for ref in paths}
    selected = []
    for _, _, _, entity in live_headings(text):
        block = section_text(text, entity)
        source = re.match(r"来源：`([^`]+)`", block)
        if source and (reference_path(source[1]) in paths or f"{location}#{entity}" in paths):
            selected.append(f"#### {entity}\n{block}")
    if selected:
        print(f"\n### 目标实体约束（{location}）\n" + "\n\n".join(selected))
    else:
        print(f"\n### 领域实体约束（无明确实体关联；动设备前核对适用条目，{location}）\n" + text)


def brief_decisions(location, body, body_start_line, required):
    refs = []
    for item in required_items(required):
        match = re.search(r"本(?:卡|文件).*?「用户决定」(?:[（(](\d{4}-\d{2}-\d{2} \d{2}:\d{2})[）)])?", item)
        if match:
            refs.append(match[1] or "")
    if not refs:
        return
    bounds = section_bounds(body, "用户决定")
    print("\n### 必读用户决定")
    if not bounds:
        print(f"{location} · 缺少「用户决定」节，请 owner 核对。")
        return
    heading, start, end = bounds
    heading_line = body_start_line + body.count("\n", 0, heading)
    first_line = body_start_line + body.count("\n", 0, start)
    entries = [(line_no, line) for line_no, line in enumerate(body[start:end].splitlines(), first_line)
               if re.match(r"^- \d{4}-\d{2}-\d{2}\b", line)]
    selected = {}
    unresolved = False
    for ref in refs:
        if len(entries) == 1 and not ref:
            matches = entries
        elif ref:
            matches = [(n, line) for n, line in entries if re.match(rf"^- {ref}(?:[｜|]|\s|$)", line)]
        else:
            matches = []
        if len(matches) == 1:
            selected.update(matches)
        else:
            unresolved = True
    if unresolved:
        print(f"{location}#L{heading_line} · 请查「用户决定」原节并核对适用条目。")
    for n, line in sorted(selected.items()):
        print(f"{location}#L{n}\n{line}")


def brief_text(a):
    if a.decisions:
        copies = all_copies(a.id)
        if len(copies) > 1:
            die(f"{a.id} 有多份，请先检查并修复重复任务")
        if not copies:
            die("找不到任务 " + a.id)
        p = copies[0]
    else:
        p = find(a.id)
    raw = p.read_bytes()
    try:
        text = normalize_card_text(raw.decode("utf-8"))
        head, body = parse(text, p.name)
    except ValueError as error:
        die(f"{error}，请先修好这个文件（tm.py check 可列出所有坏文件）")
    location = p.relative_to(ROOT).as_posix()
    body_start_line = text.count("\n", 0, len(text) - len(body)) + 1
    if a.decisions:
        bounds = section_bounds(body, "用户决定")
        decision = section_text(body, "用户决定")
        decision = re.sub(r"(?ms)^[ \t]*<!--.*?-->[ \t]*(?:\n|$)", "", decision)
        decision = re.sub(r"(?m)^- （待填）$", "", decision).strip()
        if not bounds or not decision or decision in ("无", "- 无"):
            print(f"{location} · 未记录用户决定")
            return
        heading_line = body_start_line + body.count("\n", 0, bounds[0])
        print(f"{location}#L{heading_line}\n### 用户决定\n{decision}")
        return
    pending = head.get("migration_status") == "pending"
    # 第一行给出 field --expect-version 要的版本（文件 sha256），改 status 时不用再跑 board
    print(f"state_version: {hashlib.sha256(raw).hexdigest()}  # 改 status 时传 --expect-version；之后任何写入都会让它失效")
    print(f"task: {head.get('id')} · owner {head.get('owner')} · status {head.get('status')} · path {location}")
    for k in PATH_FIELDS:
        v = head.get(k, "")
        if v and v != "无" and expand_path(v) != v:
            full = expand_path(v)
            print(f"{k}: {v} → {full}" + ("" if Path(full).exists() else "（本机不存在）"))
    print(f"next: {head.get('next', '')} · blocked_by: {head.get('blocked_by', '无')}" + (f" · tags: {head['tags']}" if head.get("tags") else ""))
    if head.get("claimed_from"): print(f"接手自：{head['claimed_from']}（原负责人再写会被拒，只能 flag）")
    tip = stale_reminder(head)
    if tip: print(tip)
    for line in pending_flags(head.get("id", ""))[:5]: print("待处理提醒：" + line[6:])
    print(("迁移未核对：接续前必须读「迁移前旧内容」；本次已随brief返回。\n" if pending else ""), end="")
    print("## 当前状态\n" + section_text(body, "当前状态"))
    required = section_text(body, "接手必读")
    if required or head.get("record_type") != "light":
        print("\n### 接手必读\n" + required)
    brief_decisions(location, body, body_start_line, required)
    brief_constraints(dom_of(p), head.get("kb", ""), required)
    if pending:
        raw = history_snapshot(body)
        if raw is None: die("迁移快照缺失，不能接续")
        print("\n### 迁移前旧内容（历史快照，不代表当前状态）\n" + raw.decode("utf-8"), end="")


def touch(head, who):
    head["updated"] = NOW(); head["updated_by"] = who

ASSIGN_LABELS = {"Cookie", "密码/密钥赋值", "Token 赋值", "中文密码"}
CODE_SUFFIXES = (".sh", ".py", ".ps1")
CODE_PATHSPEC = [f"{d}/*{s}" for d in ("agents", "skills") for s in CODE_SUFFIXES]

def scan(text, code=False):
    """code=True 用于脚本：$VAR / "$VAR" 这类运行时读取的值不算；Authorization 头只靠 Bearer 规则查字面 token。"""
    out = []
    for label, rx in SENSITIVE:
        if code and label == "Authorization": continue
        for m in rx.finditer(text):
            if code and label in ASSIGN_LABELS:
                v = re.split(r"[:=：]", m.group(0), maxsplit=1)[1].strip().strip("'\"")
                if len(v) < 4 or v.startswith(("$", "%", "{{", "<")): continue
            if label in ("卡号", "证件号"):
                # 2026-11-10：链接路径里的长数字（如 x.com/.../status/<id>）不算；卡号再加 Luhn 校验，减少误报
                if m.start() > 0 and text[m.start() - 1] in "/=?&#": continue
                if label == "卡号" and not _luhn(m.group(0)): continue
            out.append((label, m.group(0)))
    return out

def _luhn(d):
    t = 0
    for i, c in enumerate(reversed(d)):
        n = int(c)
        if i % 2: n = n * 2 - 9 if n > 4 else n * 2
        t += n
    return t % 10 == 0

def refuse_sensitive(text):
    hits = scan(text)
    if hits:
        die("拒绝写入：内容疑似含凭据/证件号/卡号（" + "、".join(l for l, h in hits[:5]) +
            "）。密码、Token、私钥、Cookie、API key 一律不存；改成「见某某文件/密码管理器」后重试。")

def audit(action, tid, who, owner="", note=""):
    line = "\t".join([NOW(), action, tid or "-", who or "-", owner or "-", note or "-"]).replace("\n", " ") + "\n"
    with open(AUDIT, "a", encoding="utf-8", newline="\n") as f: f.write(line)
    mark(AUDIT)
    try: os.chmod(AUDIT, 0o644)
    except OSError: pass

GIT_SETUP_HINT = "需要安装 Git，并运行 python3 tools/tm.py setup --remote <私有仓地址> 绑定私有仓"
SETUP_FILES = (
    "memory", "INDEX.md", "审计.log", "待同步变更.md", "rules", "tools", "模板", "templates",
    "agents", "skills", "adapters", "tests", "examples", "AGENTS.md", "CLAUDE.md", "GEMINI.md",
    "README.md", "README.en.md", "SETUP.md", "CHANGELOG.md", "VERSION", "LICENSE", ".gitignore", ".gitattributes",
)


def git(*args, check=False):
    g = ["git", "-C", str(ROOT), "-c", "user.name=tm.py", "-c", "user.email=tm@agent-work.local"]
    try:
        return subprocess.run(g + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except FileNotFoundError:
        return subprocess.CompletedProcess(args, 127, "", GIT_SETUP_HINT)

def git_net(*args):
    """pull / push 这类要联网的 git：超时放宽，不弹密码框（没配好钥匙就直接失败）。凭据用 git 自己的配置
    （SSH 部署密钥、credential helper、GIT_CONFIG_* 环境变量），tm.py 不读、不收、不打印。"""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_EDITOR="true")
    g = ["git", "-C", str(ROOT), "-c", "user.name=tm.py", "-c", "user.email=tm@agent-work.local"]
    try: return subprocess.run(g + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, env=env)
    except FileNotFoundError: return subprocess.CompletedProcess(args, 127, "", GIT_SETUP_HINT)
    except subprocess.TimeoutExpired: return subprocess.CompletedProcess(args, 124, "", "超时（180 秒），检查网络或钥匙")

TEXT_SUFFIXES = (".md", ".txt", ".log", ".yaml")

def rel(p):
    """仓库内相对路径（posix）。路径不在仓库里就报错。"""
    p = Path(p)
    if not p.is_absolute(): p = ROOT / p
    try: return Path(os.path.abspath(p)).relative_to(Path(os.path.abspath(ROOT))).as_posix()
    except ValueError: raise GitFail(f"路径不在仓库里：{p}")

def is_code(r):
    return r.split("/", 1)[0] in ("agents", "skills") and r.endswith(CODE_SUFFIXES)

def git_commit(msg, key, paths=None, *, force=False):
    """调用方已持有全局锁。key=True 表示关键动作。失败抛 GitFail（文件已写入）。
    精确提交：只暂存、扫描、提交 paths（默认本次命令写过的 TOUCHED）；别的未提交改动和别人已暂存的内容不碰。"""
    if not force and (GIT_MODE == "off" or (GIT_MODE == "key" and not key)): return
    if not (ROOT / ".git").exists(): return
    try:
        rels = sorted({rel(x) for x in (TOUCHED if paths is None else paths)})
        # 已删掉又从没进过 git 的路径（如写入失败的临时文件）不用管
        rels = [r for r in rels if (ROOT / r).exists() or git("ls-files", "--error-unmatch", "--", r).returncode == 0]
        if not rels: return
        a = git("add", "--", *rels)
        if a.returncode: raise GitFail(a.stderr.strip())
        staged = [x for x in git("diff", "--cached", "--no-renames", "--name-only", "-z", "--", *rels).stdout.split("\0") if x]
        if not staged: return
        plus = lambda d: "\n".join(l[1:] for l in d.splitlines() if l.startswith("+") and not l.startswith("+++"))
        text = [x for x in staged if x.endswith(TEXT_SUFFIXES)]
        code = [x for x in staged if is_code(x)]
        hits = (scan(plus(git("diff", "--cached", "-U0", "--", *text).stdout)) if text else []) + \
            (scan(plus(git("diff", "--cached", "-U0", "--", *code).stdout), code=True) if code else [])
        if hits:
            git("reset", "-q", "--", *staged)  # 只取消本次路径的暂存，不动文件，也不动别人的暂存
            raise GitFail("要提交的内容里有疑似凭据（" + "、".join(l for l, h in hits[:3]) +
                          "），没有提交。可能有人绕过 tm.py 手改了文件，先删掉那段再 tm.py commit")
        c = git("commit", "-q", "-m", msg, "--", *staged)
        if c.returncode and "nothing to commit" not in (c.stdout + c.stderr) and "无文件要提交" not in (c.stdout + c.stderr):
            raise GitFail((c.stderr + c.stdout).strip()[:300])
    except GitFail: raise
    except Exception as e:
        raise GitFail(str(e))

SHARED_FILES = ("INDEX.md", "审计.log", "待同步变更.md", "同步游标.txt")

def dirty_paths():
    """git status 里所有有改动的路径（含未跟踪、已删、已暂存）。"""
    out = git("status", "--porcelain=v1", "-z", "--untracked-files=all").stdout.split("\0")
    res, i = [], 0
    while i < len(out):
        e = out[i]; i += 1
        if len(e) < 4: continue
        res.append(e[3:])
        if e[0] in "RC": i += 1   # 改名的原路径
    return res

def is_shared(r):
    return r in SHARED_FILES or re.fullmatch(r"memory/[a-z]+/INDEX\.md", r) is not None

def task_writer(r):
    """任务文件 / .migrations/<id>/ 的写入者 = 头部 updated_by；文件已删就看同 ID 的其他副本，再不行看 HEAD 版本。"""
    tid = r.split("/")[1] if r.startswith(".migrations/") else Path(r).stem.split(".conflict-")[0]
    cands = [ROOT / r] if r.startswith("memory/") else []
    cands += all_copies(tid) if re.fullmatch(r"[a-z]+-\d{8}-[a-z0-9-]+", tid or "") else []
    for c in cands:
        if c.exists():
            try: return parse(c.read_bytes().decode("utf-8"), c.name)[0].get("updated_by", "")
            except (ValueError, OSError, UnicodeDecodeError): return ""
    show = git("show", f"HEAD:{r}")
    if show.returncode == 0:
        try: return parse(show.stdout)[0].get("updated_by", "")
        except ValueError: return ""
    return ""

def is_task_path(r):
    return bool(TASK_FILE.match(r) and r.startswith("memory/")) or r.startswith(".migrations/") or \
        re.fullmatch(r"memory/[a-z]+/conflicts/[^/]+\.md", r) is not None

def finish(msg, key):
    """写完文件后统一收尾：重建索引（坏文件只警告）+ 提交。提交失败退出码 3。"""
    rebuild_index()
    # 本次碰过的任务所在领域索引 + 全局索引一起提交（索引是派生文件，可能早被前一条只落盘的 log 改过）
    doms = {Path(rel(x)).parts[1] for x in list(TOUCHED) if rel(x).startswith("memory/") and len(Path(rel(x)).parts) > 2}
    if doms: mark(ROOT / "INDEX.md", *(MEM / d / "INDEX.md" for d in doms if (MEM / d / "INDEX.md").exists()))
    try: git_commit(msg, key)
    except GitFail as e:
        die(f"警告：文件已写入，但 git 提交失败：{e}\n修好后运行：python3 {ROOT}/tools/tm.py commit", 3)

STATE_LABELS = ("目标", "现状", "待验证假设", "阻碍", "下一步", "关键限制", "用户决定", "产物引用", "历史依据", "迁移状态")
LABEL_PAREN = re.compile(r"^- (" + "|".join(STATE_LABELS) + r")（([^（）\n]*)）[：:]\s*", re.M)

def normalize_state(body):
    """「- 现状（核实于…）：xx」→「- 现状：（核实于…）xx」，和 migrate 一致；否则 state_value 读不到这一项。"""
    if V2_MARKER not in body: return body
    state = section_text(body, "当前状态")
    fixed = LABEL_PAREN.sub(lambda m: f"- {m.group(1)}：（{m.group(2)}）", state)
    return body if fixed == state else replace_section(body, "当前状态", fixed)

def state_snapshot(body):
    """「当前状态」+「下一步」（旧格式卡下一步是独立一节）的文字，用来判断这次写入有没有更新它们。"""
    return section_text(body, "当前状态") + "\n" + section_text(body, "下一步")

def track_state(p, head, body):
    """卡头有 state_updated（write/new 建的）才维护：当前状态/下一步变了 → 归零重计；只记了进展 → 计数 +1。
    旧卡没有这两个字段就不加，旧命令跑老卡结果不变。"""
    if "state_updated" not in head: return
    try: _, old = parse(p.read_bytes().decode("utf-8"), p.name)
    except (OSError, ValueError, UnicodeDecodeError): old = None
    if old is None or state_snapshot(old) != state_snapshot(body):
        head["state_updated"] = NOW(); head["logs_since_state"] = "0"
    elif section_text(old, "进展记录") != section_text(body, "进展记录"):
        head["logs_since_state"] = str(int(head.get("logs_since_state") or 0) + 1)

def stale_reminder(head):
    """write 进展后调用：超过阈值就返回提醒文字（不阻挡写入）。"""
    try: logs = int(head.get("logs_since_state") or 0)
    except ValueError: logs = 0
    try: hours = (dt.datetime.now() - dt.datetime.strptime(head.get("state_updated", ""), "%Y-%m-%d %H:%M")).total_seconds() / 3600
    except ValueError: return ""
    if logs >= STALE_LOGS or (logs >= 1 and hours >= STALE_HOURS):
        return (f"提醒：「当前状态」「下一步」已经 {logs} 条进展、{int(hours)} 小时没更新（阈值 {STALE_LOGS} 条或 {STALE_HOURS} 小时）。"
                f"换个软件接手的人先看这两节，请更新：tm.py write {head.get('id')} 当前状态 < 内容")
    return ""

def write(p, head, body, msg, key=False, action="", who="", note=""):
    head["state_version"] = uuid4().hex
    body = normalize_state(body)
    track_state(p, head, body)
    if head.get("migration_status") == "pending":
        body = set_state_value(body, "迁移状态", MIGRATION_WARNING)
    if head.get("migration_schema") == "3" and history_snapshot(body) is None: die("历史快照缺失")
    sync_state_next(head, body)
    text = dump(head, body); refuse_sensitive(text)
    try: atomic_write(p, text)
    except OSError as e: die(f"写入失败，文件没改：{e}")
    audit(action or msg.split()[0], head.get("id"), who, head.get("owner"), note)
    finish(msg, key)

WINDOWS_DRIVE_PATH = re.compile(r"^[A-Za-z]:[/\\]")


def portable_roots():
    roots = [(str(AI_ROOT), ""), *LEGACY_ROOTS]
    return [(root.replace("\\", "/").rstrip("/"), sub) for root, sub in roots]


def portable_path(value):
    """把 AI 根目录下的绝对路径和旧写法改为卡片用的可移植路径。"""
    original = (value or "").strip()
    normalized = original.replace("\\", "/")
    if normalized == AI_ROOT_TOKEN or normalized.startswith(AI_ROOT_TOKEN + "/"):
        return normalized
    for prefix, sub in portable_roots():
        if not prefix:
            continue
        path, root = normalized, prefix
        if WINDOWS_DRIVE_PATH.match(prefix + "/") or (os.name == "nt" and prefix.startswith("//")):
            path, root = path.lower(), root.lower()
        if path == root or path.startswith(root + "/"):
            rest = normalized[len(prefix):].lstrip("/")
            tail = "/".join(part for part in (sub, rest) if part)
            out = AI_ROOT_TOKEN + ("/" + tail if tail else "")
            return out + ("/" if normalized.endswith("/") and not out.endswith("/") else "")
    return original


def expand_path(value):
    """展开卡片中的 AI 根目录或旧路径，保留其他路径和原有的目录尾斜杠。"""
    value = portable_path(value)
    if value != AI_ROOT_TOKEN and not value.startswith(AI_ROOT_TOKEN + "/"):
        return value
    relative = value[len(AI_ROOT_TOKEN):].strip("/")
    root = str(AI_ROOT)
    if relative:
        root = (ntpath.join(root, relative.replace("/", "\\"))
                if WINDOWS_DRIVE_PATH.match(root) else str(AI_ROOT / relative))
    return root + ("/" if relative and value.endswith("/") else "")


def default_host():
    """TM_HOST 优先；box（有 /home/box）填 box；其他机器填机器名（如 pc-b）。"""
    h = os.environ.get("TM_HOST", "").strip()
    if h: return h
    if Path("/home/box").is_dir(): return "box"
    import socket
    return (socket.gethostname().split(".")[0] or "unknown").lower()

def cmd_new(a):
    if a.domain not in DOMAINS: die(f"domain 只能是 {', '.join(DOMAINS)}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.slug): die("slug 只能用小写英文、数字和 -")
    if DAILY_SUMMARY.fullmatch(a.title.strip()): die("一件事或独立交付物一张卡，日期汇总请拆卡")
    if "\n" in a.title or "\r" in a.title: die("标题必须为单行")
    start = a.start or f"{dt.date.today():%Y%m%d}"
    if not re.fullmatch(r"20\d{6}", start): die("--start 格式是 YYYYMMDD")
    tid = f"{a.domain}-{start}-{a.slug}"
    with locked():
        folder = MEM / a.domain / "active"
        name = f"{tid}.md" if a.legacy_path else task_display_name(tid, a.title, CONFIG.get("lang"))
        p = folder / name
        number = 2
        while p.exists():
            p = folder / f"{Path(name).stem}-{number}.md"
            number += 1
        if all_copies(tid): die(f"{tid} 已存在：{all_copies(tid)[0].relative_to(ROOT)}")
        head, body = parse((ROOT / "模板" / "活跃任务.md").read_text(encoding="utf-8"), "模板")
        head.update(id=tid, title=a.title, domain=a.domain, owner=a.owner, status="进行中",
                    created=NOW(), kb=portable_path(a.kb) or "无", workdir=portable_path(a.workdir) or "无",
                    host=default_host(), next="（待填）")
        if not a.legacy_path or a.record_type == "light":
            head["record_type"] = a.record_type
        head["state_updated"] = NOW(); head["logs_since_state"] = "0"   # write 用它提醒「当前状态」过期
        if a.record_type == "light":
            body = ("# （标题）\n" + V2_MARKER + "\n\n## 当前状态\n"
                    "- 目标：（待填）\n- 现状：（待填）\n- 下一步：（待填）\n"
                    "\n## 过程记录\n### 进展记录\n")
        if a.goal:
            body = set_state_value(body, "目标", a.goal)
        touch(head, a.owner)
        body = body.replace("# （标题）", f"# {a.title}", 1)
        write(p, head, body, f"new {tid} by {a.owner}", key=True, who=a.owner)
    print(p)
    auto_sync("write")





DAILY_SUMMARY = re.compile(
    r"(?:今日|今天|每日|日常|\d{1,2}月\d{1,2}日|\d{4}[-/]\d{1,2}[-/]\d{1,2})"
    r"\s*(?:的)?(?:工作(?:记录|总结)?|事项|杂事|总结|小结|记录|汇总|待办)",
    re.IGNORECASE,
)
LOG_VERIFICATION = ("已验证", "待验证", "验证失败")
LOG_PREFIX = "- 日志 JSON "


def scope_problem(head, message):
    references = set(re.findall(r"(?<![\w-])[a-z]+-20\d{6}-[a-z0-9][a-z0-9-]*", message))
    domains = set(re.findall(r"\[(?:领域|domain)[:：]\s*([a-z]+)\]", message))
    if domains - {head.get("domain")} or references - {head.get("id")}:
        return "检测到其他任务或领域。无关工作分卡，关联任务请记入依据。"
    lines = [line for line in message.splitlines() if line.strip()]
    if len(lines) > 1:
        return "一条日志只记录一个主题。请拆分成单主题日志，独立交付物另建任务卡。"
    return ""


def log_problems(head, body):
    if DAILY_SUMMARY.fullmatch(head.get("title", "").strip()):
        yield "日期汇总标题应拆成独立任务卡"
    date = None
    for line in section_text(body, "进展记录").splitlines():
        heading = re.fullmatch(r"#### (\d{4}-\d{2}-\d{2})", line)
        if heading:
            date = heading[1]
            continue
        if line.startswith(LOG_PREFIX):
            try:
                record = json.loads(line[len(LOG_PREFIX):])
                fields = ("date", "task_id", "topic", "evidence", "verification", "text")
                if not isinstance(record, dict) or any(
                    not isinstance(record.get(field), str) or not record[field].strip()
                    for field in fields
                ):
                    raise ValueError("缺少必填字段")
                if record["date"] != date or record["task_id"] != head.get("id"):
                    raise ValueError("日期容器或任务 ID 不一致")
                if record["verification"] not in LOG_VERIFICATION:
                    raise ValueError("验证状态无效")
                if DAILY_SUMMARY.fullmatch(record["topic"].strip()):
                    raise ValueError("主题不能是日期汇总")
                problem = scope_problem(head, record["text"])
                if problem:
                    raise ValueError(problem)
            except ValueError as error:
                yield f"结构化日志无效：{error}"
        elif line.startswith("- ") and (problem := scope_problem(head, line)):
            yield problem






def state_version(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()




def cmd_board(a):
    paths = all_copies(a.id) if a.id else list(task_files("active"))
    if a.all and not a.id:
        paths.extend(task_files("archive"))
    snapshots = []
    for path in paths:
        head, body = load(path)
        snapshots.append({
            "task_id": head.get("id"), "title": head.get("title"), "owner": head.get("owner"),
            "domain": head.get("domain"), "status": head.get("status"),
            "next": head.get("next"), "blocked_by": head.get("blocked_by"),
            "path": path.relative_to(ROOT).as_posix(), "version": state_version(path),
        })
    if a.id and not snapshots:
        die("找不到任务 " + a.id)
    print(json.dumps({"schema": 1, "tasks": snapshots}, ensure_ascii=False, indent=2))






STATE_REQUIRED = ("目标", "现状", "待验证假设", "阻碍", "下一步", "关键限制")   # 模板「当前状态」必填项
STANDARD_STATE = STATE_REQUIRED + ("用户决定", "产物引用")
STATE_NOT_UNDECIDED = ("目标", "现状", "下一步")  # 这三项不能只写「未定」

def handoff_problems(head, body):
    """交接入口检查：返回问题列表，空 = 合格。只看内容，不看 owner。"""
    if V2_MARKER not in body:
        return ["还是旧格式（没有两层「当前状态」）：先 tm.py migrate ID，整理顶部后 verify-migration"]
    out = []
    if head.get("migration_status") == "pending" or state_value(body, "迁移状态"):
        out.append("迁移未核对（迁移未完成）：owner 先读「迁移前旧内容」、整理顶部，再 tm.py verify-migration")
    for label in STATE_REQUIRED:
        v = state_value(body, label)
        if not v: out.append(f"当前状态缺「{label}」")
        elif "（待填" in v or v in ("待核对", "（待核对）"): out.append(f"「{label}」还是模板占位")
        elif label in STATE_NOT_UNDECIDED and v in ("未定", "未知", "无"): out.append(f"「{label}」只写了「{v}」")
    value = re.sub(r"<!--.*?-->", "", section_text(body, "接手必读"), flags=re.S)
    lines = [l.strip() for l in value.splitlines() if l.strip()]
    if not lines or any(ph in l for l in lines for ph in HANDOVER_PLACEHOLDERS) or not [l for l in lines if "本文件「当前状态」" not in l]:
        out.append("「接手必读」没填或还是模板占位（简单任务可写「无外部必读，顶部已足够」）")
    for label, _ in scan(dump(head, body)): out.append(f"疑似敏感：{label}")
    return out

def refuse_handoff(tid, probs, verb="交出"):
    die(f"拒绝{verb} {tid}：交接入口检查没过，缺这些：\n  - " + "\n  - ".join(probs) +
        "\n用 tm.py write 补好「当前状态」和「接手必读」后重试（可先跑 tm.py check --task " + tid + " --strict）。")

def detail_text(body, name):
    """详细节（如「### 用户决定」「接手必读」）去掉 HTML 注释后的正文；没有这一节 → 空串。"""
    return re.sub(r"<!--.*?-->", "", section_text(body, name), flags=re.S).strip()

def placeholder_problems(head, body):
    """检查标准卡的当前状态和接手必读。用户没有新决定时，可留空决定节。"""
    out = []
    for name in STANDARD_STATE:
        value = state_value(body, name)
        if not value or any(ph in value for ph in HANDOVER_PLACEHOLDERS): out.append(f"「{name}」为空或仍是占位")
    required = detail_text(body, "接手必读")
    if not required or any(ph in required for ph in HANDOVER_PLACEHOLDERS):
        out.append("「接手必读」节为空或仍是占位")
    return out

def is_standard(head, body):
    """标准卡：显式 record_type=standard；或头部没写 record_type 且是 v2 格式（--legacy-path 新建的卡头部不写，缺省即标准）。"""
    kind = head.get("record_type")
    return kind == "standard" or (kind is None and V2_MARKER in body)

def archive_problems(head, body):
    if head.get("migration_status") == "pending":
        return ["迁移未核对，须先由 owner 核对迁移"]
    kind = head.get("record_type")
    if kind != "light" and is_standard(head, body):
        return placeholder_problems(head, body) + [f"「{name}」只写了「{state_value(body, name)}」"
            for name in ("目标", "现状") if state_value(body, name) in ("无", "未知", "未定")]
    if kind == "light":
        values = {"标题": head.get("title"), "owner": head.get("owner"),
                  "目标": state_value(body, "目标"), "验收结论": state_value(body, "现状")}
    else:
        live = ("\n".join(section_text(body, n) for n in ("当前状态", "已排除", "接手必读"))
                if V2_MARKER in body else body.split("## 进展记录")[0])
        return ["仍有「（待填）」占位"] if "（待填" in live else []
    return [f"「{name}」为空或仍是占位" for name, value in values.items()
            if not value or any(placeholder in value for placeholder in HANDOVER_PLACEHOLDERS)
            or name in ("目标", "验收结论", "现状") and value in ("无", "未知", "未定")]


def cmd_upgrade(a):
    with locked():
        path = find(a.id)
        head, body = load(path)
        note = guard(head, a.who)
        if head.get("record_type") != "light":
            die("只有轻卡可以升级为标准卡")
        _, template = parse((ROOT / "模板" / "活跃任务.md").read_text(encoding="utf-8"))
        for label in STANDARD_STATE:
            if not state_value(body, label):
                body = set_state_value(body, label, state_value(template, label))
        sections = []
        existing = []
        for level, section in SCHEMA_V1_SECTIONS["standard"]:
            if level != 3 or section == "进展记录":
                continue
            bounds = section_bounds(body, section)
            if bounds:
                start, _, end = bounds
                existing.append((start, end))
            content = section_text(body, section) or section_text(template, section)
            sections.append(f"### {section}\n{content}\n\n")
        for start, end in sorted(existing, reverse=True):
            body = body[:start] + body[end:]
        progress = section_bounds(body, "进展记录")
        if progress is None:
            die("轻卡缺少「进展记录」，请先修复格式")
        offset = progress[0]
        body = body[:offset] + "".join(sections) + body[offset:]
        head["record_type"] = "standard"
        errors, _ = schema_problems(head, body)
        if errors:
            die("无法升级：卡片格式有误（文件未改）：" + "；".join(errors))
        touch(head, a.who)
        write(path, head, body, f"upgrade {a.id} by {a.who}", key=True, who=a.who, note=note)


COMPLETION_EMPTY = re.compile(r"(?:无|none|n/a|done)[.。]?", re.I)


def completion_problems(head, body):
    problems = archive_problems(head, body)
    if head.get("status") in ("等用户", "待接手"):
        problems.append(f"状态为「{head['status']}」，请留在原卡")
    blockers = (head.get("blocked_by", ""), state_value(body, "阻碍"))
    if any(value.strip() and not COMPLETION_EMPTY.fullmatch(value.strip()) for value in blockers):
        problems.append("仍有阻碍")
    if V2_MARKER in body:
        next_step = state_value(body, "下一步")
        # 老轻卡曾允许缺省下一步。已经明确记录的后续任务仍须留在原卡。
        missing_light_next = head.get("record_type") == "light" and next_step in ("", "（待填）")
        closed = COMPLETION_EMPTY.fullmatch(next_step) or re.fullmatch(r"无[（(](?:已完成|已结案)[）)]|已完成|已结案|已归档", next_step)
        if not missing_light_next and not closed:
            problems.append("仍有下一步；完成后将「下一步」写为「无」")
    return problems


def cmd_archive(a):
    with locked():
        p = find(a.id); head, body = load(p); note = guard(head, a.who)
        if head.get("migration_status") == "pending": die("迁移未核对：先读旧内容并由owner执行verify-migration，不能归档")
        problems = completion_problems(head, body) if a.result == "done" else []
        if problems:
            die("暂不能归档为完成：" + "；".join(problems))
        decision = section_text(body, "用户决定")
        if a.result == "done" and detail_text(body, "用户决定") == "- （待填）":
            body = replace_section(body, "用户决定", re.sub(r"(?m)^- （待填）$", "", decision))
        head["status"] = {"done": "已完成", "cancelled": "已取消", "merged": "已合并"}[a.result]
        head["closed"] = NOW(); touch(head, a.who)
        dst = MEM / dom_of(p) / "archive" / dt.date.today().strftime("%Y-%m") / p.name
        if dst.exists(): die(f"归档目标已存在：{dst.relative_to(ROOT)}")
        text = dump(head, body); refuse_sensitive(text)
        try: atomic_write(dst, text)   # 第 1 步：写到 archive
        except OSError as e: die(f"写入失败，文件没改：{e}")
        p.unlink(); mark(p)             # 第 2 步：删 active。两步之间中断 → check 会报，tm.py repair 修
        audit("archive", a.id, a.who, head.get("owner"), note)
        finish(f"archive {a.id} by {a.who}（{a.result}）", True)
    print(dst)
    auto_sync("write")

VOLATILE_HEAD = {"status", "closed", "updated", "updated_by", "domain", "state_version"}   # 归档/搬家会改的头部字段，比较时忽略

def same_content(x, y):
    """两份是否「只差归档/搬家时会改的头部字段」。读不了就当不同。"""
    try:
        (hx, bx), (hy, by) = (parse(q.read_bytes().decode("utf-8"), q.name) for q in (x, y))
    except (ValueError, OSError, UnicodeDecodeError): return x.read_bytes() == y.read_bytes()
    strip = lambda h: {k: v for k, v in h.items() if k not in VOLATILE_HEAD}
    return bx == by and strip(hx) == strip(hy)

def cmd_repair(a):
    """同一 ID 多份时只留一份权威文件：
    - 有归档且归档那份有 closed（已写完最终版）→ 留最新那份归档；
    - 否则留进行中那份：多份进行中时优先「头部 domain 与所在目录一致」的，再比 updated 最新的。
    其余副本：和权威文件内容相同（只差 status/closed/updated 等头部字段）→ 删（git 历史可找回）；
    内容不同 → 不删、不覆盖，移到 memory/<领域>/conflicts/<id>.conflict-<时间>.md，两份都保留，提示人工合并。"""
    with locked():
        acts, arcs = active_copies(a.id), archived_copies(a.id)
        if len(acts) + len(arcs) < 2: die(f"{a.id} 没有重复，不需要修复")
        heads = {c: load(c)[0] for c in acts + arcs}
        if acts: guard(heads[acts[0]], a.who)
        done = [c for c in arcs if heads[c].get("closed")]
        if done or not acts:
            keep = (done or arcs)[-1]
        else:
            keep = max(acts, key=lambda c: (heads[c].get("domain") == dom_of(c), heads[c].get("updated", "")))
        removed, kept = [], []
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        for c in acts + arcs:
            if c == keep: continue
            if same_content(c, keep):
                c.unlink(); mark(c); removed.append(c); continue
            dst = MEM / dom_of(c) / "conflicts" / f"{a.id}.conflict-{stamp}-{'active' if c in acts else 'archive'}.md"
            n = 1
            while dst.exists(): dst = dst.with_name(dst.stem + f"-{n}.md"); n += 1
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(c, dst); mark(c, dst); kept.append((c, dst))
        if kept:
            kh, kb = load(keep)
            lines = "；".join(f"{c.relative_to(ROOT)} 与本文件内容不同，原样另存 {d.relative_to(ROOT)}" for c, d in kept)
            kb = append_section(kb, "进展记录", f"- {NOW()} {a.who}：repair 发现差异副本，未覆盖：{lines}；待人工合并后删除 conflicts/ 副本")
            text = dump(kh, kb); refuse_sensitive(text); atomic_write(keep, text)
            append_flag(a.who, a.id, "建议更正", f"repair 发现 {len(kept)} 份内容不同的副本，已另存 conflicts/ 待人工合并：" +
                        "、".join(str(d.relative_to(ROOT)) for _, d in kept))
        audit("repair", a.id, a.who, heads[keep].get("owner"), "保留 " + str(keep.relative_to(ROOT)) +
              (f"；差异副本另存 {len(kept)} 份" if kept else ""))
        finish(f"repair {a.id} by {a.who}", True)
    print(f"保留 {keep.relative_to(ROOT)}" + (f"；删除（内容相同）{', '.join(str(r.relative_to(ROOT)) for r in removed)}" if removed else ""))
    if kept:
        print("注意：下面这些副本和保留的那份内容不同，没有覆盖，两份都在，请人工对比合并：")
        for c, d in kept: print(f"  {d.relative_to(ROOT)}（原位置 {c.relative_to(ROOT)}）  对比：diff {keep.relative_to(ROOT)} {d.relative_to(ROOT)}")

def cmd_move(a):
    """跨领域转移。ID 不改（知识库待办、待同步变更、审计.log、git 历史都用 ID 引用，改名会断链）；
    只把文件移到 memory/<新领域>/active/ 并把头部 domain 改成新领域。顺序：先改名（git mv / rename，原子），
    再写新内容；中途中断时文件已在新目录、domain 还是旧值，check 会报，重跑同一条 move 即可。"""
    if a.to not in DOMAINS: die(f"--to 只能是 {', '.join(DOMAINS)}")
    if not (a.reason or "").strip(): die("move 必须写 --reason 原因")
    refuse_sensitive(a.reason)
    with locked():
        p = find(a.id); head, body = load(p); note = guard(head, a.who)
        src_dom, old_dom = dom_of(p), head.get("domain", "")
        if src_dom == a.to and old_dom == a.to: die(f"{a.id} 已经在 {a.to}，不用移")
        dst = MEM / a.to / "active" / p.name
        if dst != p:
            if dst.exists(): die(f"迁移目标已存在：{dst.relative_to(ROOT)}")
            dst.parent.mkdir(parents=True, exist_ok=True); mark(p, dst)
            moved = False
            if (ROOT / ".git").exists() and GIT_MODE != "off":
                try:
                    rel = str(p.relative_to(ROOT))
                    moved = git("ls-files", "--error-unmatch", rel).returncode == 0 and \
                        git("mv", rel, str(dst.relative_to(ROOT))).returncode == 0
                except (OSError, subprocess.SubprocessError): moved = False   # 没有 git 就普通改名
            if not moved:
                try: os.replace(p, dst)
                except OSError as e: die(f"移动失败，文件没动：{e}")
        head["domain"] = a.to; touch(head, a.who)
        line = f"- {NOW()} {a.who}：领域 {old_dom or src_dom} → {a.to}（ID 不变），原因：{a.reason}"
        write(dst, head, append_section(body, "进展记录", line), f"move {a.id} by {a.who}（{old_dom or src_dom}→{a.to}）",
              key=True, action="move", who=a.who, note=f"{old_dom or src_dom}→{a.to}：{a.reason}" + (f"；{note}" if note else ""))
    print(dst)

def commit_groups(who=None):
    """把没提交的 tm 管理文件按写入者分组：{写入者: [路径]}。who 给定时只要自己（含曾用名）那组。
    公共文件（索引、审计.log 等）单独返回；任务以外的文件只列出来，不提交。"""
    groups, shared, others = {}, [], []
    names = aliases(who) if who else None
    for r in dirty_paths():
        if is_shared(r): shared.append(r)
        elif re.fullmatch(r"events/[a-z0-9-]+/[a-f0-9]{32}\.json", r):
            try: writer = json.loads((ROOT / r).read_text(encoding="utf-8"))["author"]
            except (OSError, ValueError, KeyError): writer = "未知"
            if names is None or writer in names: groups.setdefault(writer, []).append(r)
            else: others.append(r)
        elif is_task_path(r):
            w = task_writer(r) or "未知"
            if names is None or w in names: groups.setdefault(w, []).append(r)
            else: others.append(r)
        elif re.fullmatch(r"agents/[^/]+/PROMPT\.md", r) and names is None: groups.setdefault("tm.py", []).append(r)
        else: others.append(r)
    return groups, shared, others

def cmd_commit(a, msg="commit 补提交"):
    if not shutil.which("git"): die(GIT_SETUP_HINT, 3)
    if not (ROOT / ".git").exists(): die("纯本地目录，请先运行 python3 tools/tm.py setup --remote <私有仓地址>", 3)
    with locked():
        rebuild_index()
        groups, shared, others = commit_groups(getattr(a, "who", None))
        extra = []
        for x in getattr(a, "paths", None) or []:
            r = rel(x)
            if not (ROOT / r).exists() and git("ls-files", "--error-unmatch", "--", r).returncode: die(f"没有这个路径：{x}")
            extra.append(r)
        jobs = [(w, ps) for w, ps in sorted(groups.items())]
        if extra or shared or not jobs:
            who = getattr(a, "who", None) or "tm.py"
            jobs = [(w, ps) for w, ps in jobs if w != who] + [(who, groups.get(who, []) + extra + shared)]
        try:
            for w, ps in jobs:
                git_commit(f"{msg} - by {w}" + ("" if w == (getattr(a, "who", None) or w) else f"（{a.who or 'tm.py'} 代提交）"), True, paths=ps)
        except GitFail as e: die(f"git 提交失败：{e}", 3)
        left = [r for r in others if r not in extra and not any(r.startswith(e.rstrip("/") + "/") for e in extra)]
        if left:
            print(f"没提交（不是你写的或不是 tm 管理的文件，共 {len(left)} 个）：" + "、".join(left[:8]) + ("…" if len(left) > 8 else ""), file=sys.stderr)
        if not getattr(a, "quiet", False): print(git("log", "-1", "--format=%h %s").stdout.strip())

def task_files(kind, dom=None):
    """kind = active | archive；dom=None 表示所有领域。"""
    for d in ([MEM / dom] if dom else domain_dirs()):
        folder = d / kind
        if folder.is_dir():
            yield from sorted(folder.rglob("*.md")) if kind == "archive" else sorted(folder.glob("*.md"))

def rows(kind, dom=None, warn=True):
    for p in task_files(kind, dom):
        try:
            head, body = parse(p.read_bytes().decode("utf-8"), p.name)
            sync_state_next(head, body)
        except (ValueError, OSError) as e:
            if warn: print(f"警告：跳过坏文件 {p.relative_to(ROOT)}（{e}）", file=sys.stderr)
            continue
        yield p, head

def write_if_changed(path, text):
    if not path.exists() or path.read_text(encoding="utf-8") != text: atomic_write(path, text)

def index_text(dom=None):
    """dom=None → 全局索引（链接相对 ROOT）；否则本领域索引（链接相对 memory/<领域>/）。内容只取决于任务文件，确定、可重复。"""
    base = MEM / dom if dom else ROOT
    link = lambda p: p.relative_to(base).as_posix()
    if dom:
        out = [f"# {DOMAINS.get(dom, dom)}（{dom}）任务索引（tm.py 自动生成，请勿手改）",
               "短入口 + 当前身份；按需读本领域索引，接手先读当前状态和接手必读；迁移未核对时必须读同文件旧内容。全局索引仅跨领域时读，知识库索引仅需背景时读。", "",
               "| ID | 标题 | 状态 | owner | 最后更新 | 下一步 | 知识库待办 |", "|---|---|---|---|---|---|---|"]
    else:
        out = ["# 全局任务索引（tm.py 自动生成，请勿手改）",
               "只在跨领域交接、知识库汇总时读；平时读自己领域的 memory/<领域>/INDEX.md。",
               "领域索引：" + ("、".join(f"[{d.name}](memory/{d.name}/INDEX.md)" for d in domain_dirs()) or "（暂无）"), "",
               "| 领域 | ID | 标题 | 状态 | owner | 最后更新 | 下一步 | 知识库待办 |", "|---|---|---|---|---|---|---|---|"]
    act = sorted(rows("active", dom, warn=False), key=lambda r: (dom_of(r[0]), r[1].get("updated", ""), r[0].name))
    for p, h in act:
        cells = [f"[{h.get('id', p.stem)}]({link(p)})", h.get("title"), h.get("status", "") + ("（迁移未核对）" if h.get("migration_status") == "pending" else ""), h.get("owner"),
                 h.get("updated"), h.get("next", ""), h.get("kb", "")]
        if not dom: cells.insert(0, DOMAINS.get(dom_of(p), dom_of(p)))
        out.append("| " + " | ".join(str(c) for c in cells) + " |")
    out += ["", "## 最近 30 天归档", "", "| ID | 标题 | 结果 | 关闭 |", "|---|---|---|---|"]
    cutoff = (dt.datetime.now() - dt.timedelta(days=30)).strftime("%Y-%m-%d")
    arc = [r for r in rows("archive", dom, warn=False) if r[1].get("closed", "") >= cutoff]
    for p, h in sorted(arc, key=lambda r: (r[1].get("closed", ""), r[0].name), reverse=True):
        out.append(f"| [{h.get('id', p.stem)}]({link(p)}) | {h.get('title')} | {h.get('status')} | {h.get('closed')} |")
    return "\n".join(out) + "\n"

def rebuild_index():
    """每次写入后调用：全局 + 所有已存在领域的本地索引全部按文件内容重算，内容没变的不重写（不制造无意义 diff）。"""
    for _ in rows("active"): pass  # 只为对坏文件打警告
    write_if_changed(ROOT / "INDEX.md", index_text())
    for d in domain_dirs(): write_if_changed(d / "INDEX.md", index_text(d.name))




def append_flag(who, task, kind, text):
    line = f"- [ ] {NOW()}｜{kind}｜{who}｜{task or '-'}｜{text}\n"
    refuse_sensitive(line)
    p = ROOT / "待同步变更.md"
    old = p.read_text(encoding="utf-8") if p.exists() else "# 待同步重要变更（tm.py flag 追加；记录助手处理后把 [ ] 改成 [x]）\n\n"
    atomic_write(p, old + line)

def task_problems(tid):
    """单卡检查：返回 (错误, 警告) 两个列表，按出现顺序；check --task 和 write 写完后的自动检查共用。"""
    copies = all_copies(tid)
    if not copies: die("找不到任务 " + tid)
    errors, warnings = [], []
    if len(copies) != 1: errors.append("同一 ID 多份：" + tid)
    for p in copies:
        text = p.read_bytes().decode("utf-8")
        for label, _ in scan(text): errors.append(f"疑似敏感：{p.relative_to(ROOT)}：{label}（不显示值）")
        try: head, body = parse(text, p.name)
        except ValueError as e:
            errors.append(str(e)); continue
        warnings.extend(log_problems(head, body))
        errs, warns = schema_problems(head, body, archived=p.parent.name != "active")
        errors.extend(f"格式 v1 错误：{x}" for x in errs)
        warnings.extend(f"格式 v1 警告：{x}" for x in warns)
        if head.get("domain") != dom_of(p) or head.get("id") != tid: errors.append("任务身份/领域不符：" + tid)
        if head.get("migration_status") == "pending": warnings.append("迁移未核对：接续前必须读迁移前旧内容：" + tid)
        if head.get("migration_schema") == "3" and history_snapshot(body) is None: die("历史快照缺失")
        if V2_MARKER in body:
            expected = state_value(body, "下一步").splitlines()
            if expected and "（待填" not in expected[0] and head.get("next") != expected[0].strip()[:60].rstrip():
                errors.append("next 与当前状态不一致：" + tid)
        if len(text) > 12000: warnings.append("任务文件偏大：" + tid)
        if head.get("record_type") != "light" and handover_empty(p): warnings.append("接手必读未填：" + tid)
        if p.parent.name == "active":
            warnings.extend("完成归档检查：" + x for x in archive_problems(head, body))
        stale = (dt.datetime.now() - dt.timedelta(days=7)).strftime("%Y-%m-%d")
        if head.get("status") == "进行中" and head.get("updated", "") < stale: warnings.append("超过7天未更新：" + tid)
    return errors, warnings

def check_one_task(tid, strict):
    copies = all_copies(tid)
    if not copies: die("找不到任务 " + tid)
    bad = 0; warnings = 0
    if len(copies) != 1:
        print("同一 ID 多份：" + tid); bad += 1
    for p in copies:
        text = p.read_bytes().decode("utf-8")
        for label, _ in scan(text):
            print(f"疑似敏感：{p.relative_to(ROOT)}：{label}（不显示值）"); bad += 1
        try: head, body = parse(text, p.name)
        except ValueError as e:
            print(str(e)); bad += 1; continue
        for problem in log_problems(head, body):
            print(problem); warnings += 1
        errs, warns = schema_problems(head, body, archived=p.parent.name != "active")
        for problem in errs: print(f"格式 v1 错误：{problem}"); bad += 1
        for problem in warns: print(f"格式 v1 警告：{problem}"); warnings += 1
        if head.get("domain") != dom_of(p) or head.get("id") != tid:
            print("任务身份/领域不符：" + tid); bad += 1
        if head.get("migration_status") == "pending":
            print("迁移未核对：接续前必须读迁移前旧内容：" + tid); warnings += 1
        if head.get("migration_schema") == "3" and history_snapshot(body) is None: die("历史快照缺失")
        if V2_MARKER in body:
            expected = state_value(body, "下一步").splitlines()
            if expected and "（待填" not in expected[0] and head.get("next") != expected[0].strip()[:60].rstrip():
                print("next 与当前状态不一致：" + tid); bad += 1
        if len(text) > 12000: print("任务文件偏大：" + tid); warnings += 1
        if head.get("record_type") != "light" and handover_empty(p): print("接手必读未填：" + tid); warnings += 1
        if p.parent.name == "active":
            for problem in archive_problems(head, body):
                print("完成归档检查：" + problem); warnings += 1
        stale = (dt.datetime.now() - dt.timedelta(days=7)).strftime("%Y-%m-%d")
        if head.get("status") == "进行中" and head.get("updated", "") < stale:
            print("超过7天未更新：" + tid); warnings += 1
    print(f"仅检查 {tid}：错误{bad}，警告{warnings}")
    sys.exit(1 if bad or (strict and warnings) else 0)


def cmd_check(a):
    if getattr(a, "task", None): return check_one_task(a.task, a.strict)
    bad = 0; warns = 0
    def warn(msg):
        nonlocal warns; warns += 1; print(msg)
    tasks = list(task_files("active")) + list(task_files("archive"))
    scanned = list(ROOT.glob("*.md")) + [q for d in domain_dirs() for q in d.rglob("*.md")] + \
        [q for top in ("agents", "skills", "adapters", "模板") if (ROOT / top).is_dir()
         for q in sorted((ROOT / top).rglob("*")) if q.suffix in (".md", ".yaml") + CODE_SUFFIXES and q.is_file()
         and not (top in ("adapters", "模板") and q.suffix in CODE_SUFFIXES)]
    for p in scanned:
        text = p.read_bytes().decode("utf-8")
        for label, h in scan(text, code=p.suffix in CODE_SUFFIXES):
            print(f"疑似敏感：{p.relative_to(ROOT)}：{label}（不显示值）"); bad += 1
        if len(text) > 12000: warn(f"偏大（>12000 字符，建议把细节移到工作目录）：{p.relative_to(ROOT)}")
    for p in tasks:
        try: h, task_body = parse(p.read_bytes().decode("utf-8"), p.name)
        except ValueError as e: print(f"坏文件：{p.relative_to(ROOT)}（{e}）"); bad += 1; continue
        if h.get("migration_schema") == "3" and history_snapshot(task_body) is None: die("历史快照缺失")
        for problem in log_problems(h, task_body):
            warn(f"{p.relative_to(ROOT)}：{problem}")
        errs, schema_warns = schema_problems(h, task_body, archived="archive" in p.relative_to(MEM).parts)
        for problem in errs: print(f"格式 v1 错误：{p.relative_to(ROOT)}：{problem}"); bad += 1
        for problem in schema_warns: warn(f"格式 v1 警告：{p.relative_to(ROOT)}：{problem}")
        if h.get("domain") != dom_of(p):
            print(f"领域不符：{p.relative_to(ROOT)} 头部 domain={h.get('domain')}（move 中断？重跑 tm.py move {p.stem} --to {dom_of(p)} …）"); bad += 1
    seen = {}
    for p in tasks:
        tid = identity(p)
        if not tid: print(f"缺少或无效任务 ID：{p.relative_to(ROOT)}"); bad += 1; continue
        seen.setdefault(tid, []).append(p)
    for tid, ps in sorted(seen.items()):
        if len(ps) > 1:
            print(f"同一 ID 多份（只能有一份权威文件）：{'、'.join(str(p.relative_to(ROOT)) for p in ps)}，修复：tm.py repair {tid} --as <owner>"); bad += 1
    for old in ("active", "archive"):
        left = [q for q in (ROOT / old).rglob("*.md")] if (ROOT / old).is_dir() else []
        if left: print(f"旧平铺目录 {old}/ 里还有 {len(left)} 个任务文件（2026-11-02 起按领域放 memory/<领域>/{old}/）"); bad += 1
    for d in DOMAINS:   # 只警告：2026-11-03 前任务放在根目录 <领域>/，现在应在 memory/<领域>/
        if (ROOT / d).is_dir():
            n = len(list((ROOT / d).rglob("*.md")))
            warn(f"警告：根目录残留旧领域目录 {d}/（{n} 个 .md；2026-11-03 起放 memory/{d}/，请 git mv 过去）")
    for p, h in rows("active", warn=False):
        if h.get("migration_status") == "pending": warn("迁移未核对：接续前必须读迁移前旧内容：" + p.stem)
        if h.get("record_type") != "light" and handover_empty(p): warn(f"警告：{h.get('id', p.stem)}「接手必读」没填或还是模板占位（owner {h.get('owner')}；用 tm.py write 写最多 5 个文件）")
    for p in task_files("archive"):   # 只警告：已归档的 standard 卡若仍有占位（2026-12-01 前漏过的卡），不改卡
        try: h, b = parse(p.read_bytes().decode("utf-8"), p.name)
        except (ValueError, OSError, UnicodeDecodeError): continue
        if is_standard(h, b):
            for problem in placeholder_problems(h, b):
                warn(f"警告：已归档 standard 卡仍有占位：{h.get('id', p.stem)}：{problem}（owner {h.get('owner')}；只警告，不改卡）")
    for msg in agents_warnings(): warn("警告：" + msg)
    for d in domain_dirs():
        for q in sorted((d / "conflicts").glob("*.md")) if (d / "conflicts").is_dir() else []:
            warn(f"repair 留下的差异副本待人工合并：{q.relative_to(ROOT)}（合并进正本后删掉它）")
    leftovers = [t for t in ROOT.rglob(".tmp-*") if ".git" not in t.parts]
    for t in leftovers: warn(f"残留临时文件：{t.relative_to(ROOT)}（写入中断留下的，可删）")
    stale = (dt.datetime.now() - dt.timedelta(days=7)).strftime("%Y-%m-%d")
    for p, h in rows("active", warn=False):
        if h.get("updated", "") < stale and h.get("status") == "进行中":
            warn(f"超过 7 天没更新：{h.get('id')}（owner {h.get('owner')}）")
    if (ROOT / ".git").exists():  # 审计：非 tm.py 提交改了任务文件（只提示，不算失败；纯改名 R100 不算改内容）
        log = git("log", "-M", "--format=@@%h\t%ad\t%s", "--date=format:%m-%d %H:%M", "--name-status",
                  "--", *TASK_PATHSPEC).stdout
        for chunk in log.split("@@")[1:]:
            first, *files = chunk.strip().splitlines()
            h, d, s = (first.split("\t") + ["", ""])[:3]
            if s.split(" ")[0].rstrip(":") in TM_VERBS: continue
            touched = [f.split("\t") for f in files if f.strip()]
            if any(not st.startswith("R100") and any(TASK_FILE.match(x) for x in paths) for st, *paths in touched):
                print(f"审计提示：非 tm.py 提交改了任务文件：{h} {d} {s}")
        dirty = git("status", "--porcelain").stdout.strip()
        if dirty: print(f"未提交的改动 {len(dirty.splitlines())} 个文件（正常；关键动作或 tm.py commit 时会提交）")
    if getattr(a, "strict", False) and warns and not bad:
        print(f"--strict：有 {warns} 条警告，按失败处理（审计提示、未提交改动不算）")
    sys.exit(1 if bad or (getattr(a, "strict", False) and warns) else 0)

HANDOVER_PLACEHOLDERS = ("（如：", "（待填")

def handover_empty(p):
    """「接手必读」去掉注释后为空、只有模板默认的第 1 行，或还含模板占位文字 → True。"""
    _, body = parse(p.read_bytes().decode("utf-8"), p.name)
    value = section_text(body, "接手必读")
    if not value: return True
    inner = re.sub(r"<!--.*?-->", "", value, flags=re.S)
    lines = [l.strip() for l in inner.splitlines() if l.strip()]
    if any(ph in l for l in lines for ph in HANDOVER_PLACEHOLDERS): return True
    if any("无外部必读" in l for l in lines): return False
    return not [l for l in lines if "本文件「当前状态」" not in l]

def parse_yaml(text):
    """极简 YAML：只支持本仓库 config.yaml 用到的写法——`键: 值`、缩进的子映射、缩进的 `- 项` 列表、`[a, b]`、# 注释。
    不引入依赖（PyYAML 不是每台机器都有）。"""
    text = normalize_text(text)
    root = {}; stack = [(-1, root)]   # (所属键的缩进, 容器)
    pending = None                    # 值为空的键 (映射, 键, 缩进)：看下一行是子映射还是列表
    for raw in text.splitlines():
        if raw.lstrip().startswith("#"): continue
        line = re.sub(r"\s+#.*$", "", raw).rstrip()
        if not line.strip(): continue
        ind = len(line) - len(line.lstrip()); t = line.strip()
        if pending:
            m, k, pind = pending; pending = None
            if ind > pind:
                m[k] = [] if t.startswith("-") else {}
                stack.append((pind, m[k]))
        while len(stack) > 1 and ind <= stack[-1][0]: stack.pop()
        cur = stack[-1][1]
        if t == "-" or t.startswith("- "):
            if not isinstance(cur, list): raise ValueError(f"列表项位置不对：{raw.strip()}")
            cur.append(_scalar(t[1:])); continue
        if isinstance(cur, list) or ":" not in t: raise ValueError(f"看不懂这一行：{raw.strip()}")
        k, v = (x.strip() for x in t.split(":", 1))
        if v: cur[k] = _scalar(v)
        else: cur[k] = ""; pending = (cur, k, ind)
    return root

def _scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"": return v[1:-1]
    return v

def read_config(name):
    p = AGENTS_DIR / name / "config.yaml"
    return parse_yaml(p.read_text(encoding="utf-8"))

def agent_names():
    return sorted(d.name for d in AGENTS_DIR.iterdir() if d.is_dir()) if AGENTS_DIR.is_dir() else []

def as_list(v):
    return v if isinstance(v, list) else ([v] if v else [])

def profile_description(agent_id):
    import json
    p = PROFILES / agent_id / "profile.json"
    return json.loads(p.read_text(encoding="utf-8")).get("description", "")

def prompt_body(path):
    """PROMPT.md 去掉第一行导出头和其后一个空行，剩下的就是 bot 描述原文。"""
    if not path.exists(): return None
    text = path.read_text(encoding="utf-8-sig")
    first, _, rest = text.partition("\n")
    if not first.startswith("（由 tm.py agents export"): return text
    return rest[1:] if rest.startswith("\n") else rest

def agents_warnings():
    out = []
    for name in agent_names():
        d = AGENTS_DIR / name
        # AGENT.md 缺失时回退到 agents/COMMON.md，不算问题
        need = ("PROMPT.md", "config.yaml") if COMMON_AGENT.is_file() else ("AGENT.md", "PROMPT.md", "config.yaml")
        miss = [f for f in need if not (d / f).exists()]
        if miss: out.append(f"agents/{name}/ 缺 {'、'.join(miss)}")
        if (d / "AGENT.md").exists():
            top = (d / "AGENT.md").read_text(encoding="utf-8-sig").splitlines()[:5]
            template = next((line for line in top if "本人填写" in line), "")
            draft = next((line for line in top if "草稿" in line or "试用稿" in line), "")
            if template: out.append(f"agents/{name}/AGENT.md 还是模板（{template.strip()}）")
            elif draft: out.append(f"agents/{name}/AGENT.md 是草稿（{draft.strip()}）")
        if not (d / "config.yaml").exists(): continue
        try: cfg = read_config(name)
        except (ValueError, OSError) as e: out.append(f"agents/{name}/config.yaml 读不了：{e}"); continue
        doms = as_list(cfg.get("domains"))
        if not doms: out.append(f"agents/{name}/config.yaml 没写 domains")
        for x in doms:
            if x not in DOMAINS: out.append(f"agents/{name}/config.yaml 的领域代号 {x} 不认识（只能是 {', '.join(DOMAINS)}）")
        sk = cfg.get("skills") if isinstance(cfg.get("skills"), dict) else {}
        for s in as_list(sk.get("shared")) + as_list(sk.get("own")):
            if not (ROOT / "skills" / s / "SKILL.md").exists(): out.append(f"agents/{name}/config.yaml 引用的技能 skills/{s}/SKILL.md 不存在")
        for x in as_list(cfg.get("former_names")):
            if str(x) == str(cfg.get("bot_name", "")): out.append(f"agents/{name}/config.yaml 的 former_names 里有现名 {x}")
        aid = cfg.get("agent_id", "")
        if not aid: out.append(f"agents/{name}/config.yaml 没写 agent_id"); continue
        try: desc = profile_description(aid)
        except (OSError, ValueError): continue   # 岗位配置源可选
        if (d / "PROMPT.md").exists() and prompt_body(d / "PROMPT.md") != desc.rstrip("\n") + "\n":
            out.append(f"agents/{name}/PROMPT.md 和当前 bot 描述不一致，跑 tm.py agents export --agent {name}")
    sk_dir = ROOT / "skills"   # 技能整目录复制：SKILL.md 里引用的相对 scripts/ references/ 必须在
    for s in sorted(d for d in sk_dir.iterdir() if (d / "SKILL.md").is_file()) if sk_dir.is_dir() else []:
        refs = set(re.findall(r"(?<![\w/.-])((?:scripts|references)/[\w./-]*[\w])", (s / "SKILL.md").read_text(encoding="utf-8")))
        for r in sorted(refs):
            if not (s / r).exists(): out.append(f"skills/{s.name}/SKILL.md 引用的 {r} 在仓库里没有（整目录复制过来）")
    return out

def agent_short_name(who):
    """短名或 bot 名（含曾用名）→ agents/ 下的短名；找不到返回原值。"""
    if (AGENTS_DIR / who).is_dir(): return who
    for n in agent_names():
        try: cfg = read_config(n)
        except (ValueError, OSError): continue
        if who == str(cfg.get("bot_name", "")) or who in {str(x) for x in as_list(cfg.get("former_names"))}: return n
    return who

def cmd_agent_doc(a):
    """只读：输出某个岗位的说明。agents/<短名>/AGENT.md 不存在时回退到 agents/COMMON.md，退出码仍为 0。"""
    name = agent_short_name(a.who)
    own = AGENTS_DIR / name / "AGENT.md" if re.fullmatch(r"\w[\w.-]*", name) else None
    if own and own.is_file():
        print(f"# 来源：agents/{name}/AGENT.md\n"); print(own.read_text(encoding="utf-8-sig"), end=""); return
    if not COMMON_AGENT.is_file(): die(f"agents/{name}/AGENT.md 不存在，公共说明 agents/COMMON.md 也不存在")
    print(f"# 来源：agents/COMMON.md（agents/{name}/AGENT.md 不存在，使用公共说明）\n")
    print(COMMON_AGENT.read_text(encoding="utf-8-sig"), end="")




SECRET_IN_URL = re.compile(r"(://)[^/@\s]+@")

def quiet_err(r):
    """git 报错只留前几行，URL 里万一带了 用户:密码@ 也抹掉。"""
    msg = SECRET_IN_URL.sub(r"\1***@", (r.stderr or r.stdout or "").strip())
    return "\n".join("    " + l for l in msg.splitlines()[:6]) or "    （git 没有输出）"

def rebasing():
    return any((ROOT / git("rev-parse", "--git-path", d).stdout.strip()).exists() for d in ("rebase-merge", "rebase-apply"))

def tracking_ref(remote, branch):
    return f"refs/remotes/{remote}/{branch}"

def fetch_branch(remote, branch):
    """只取远程这一个分支，写进 refs/remotes/<远程>/<分支>。全限定 refspec：
    不受 branch.<分支>.merge 多值（git pull 会报 Cannot rebase onto multiple branches）、
    remote.<远程>.fetch 多条规则或与分支同名的 tag 影响。"""
    return git_net("fetch", "-q", "--no-tags", remote, f"+refs/heads/{branch}:{tracking_ref(remote, branch)}")

def pull_rebase(remote, branch):
    """先 fetch 该分支，再 rebase 到 refs/remotes/<远程>/<分支>（不用 git pull，见 fetch_branch）；
    冲突就 rebase --abort 退回拉之前的样子，报错让人处理。返回 None 表示成功，否则是错误信息。"""
    ls = git_net("ls-remote", "--exit-code", remote, f"refs/heads/{branch}")
    if ls.returncode == 2: return None            # 远程还没有这个分支（第一次推）：没东西可拉
    if ls.returncode: return "连不上远程（网络或钥匙问题）：\n" + quiet_err(ls)
    f = fetch_branch(remote, branch)
    if f.returncode: return f"git fetch {remote} {branch} 失败（网络、钥匙或远程分支问题）：\n" + quiet_err(f)
    r = git("rebase", "--no-autostash", tracking_ref(remote, branch))
    if r.returncode == 0: return None
    if rebasing():
        files = [x for x in git("diff", "--name-only", "--diff-filter=U", "-z").stdout.split("\0") if x]
        ab = git("rebase", "--abort")
        return ("拉取时和别人的提交冲突" + (f"（{'、'.join(files[:5])}）" if files else "") +
                ("，已 git rebase --abort，本地提交原样保留。" if ab.returncode == 0 else "，而且 git rebase --abort 失败，请人工处理：\n" + quiet_err(ab)) +
                "\n处理：同一张卡同一时刻只归一个会话写。先找正在写这张卡的会话，商量好由谁写，"
                "再手动 git pull --rebase 解决冲突（不要强推、不要手改 INDEX.md，冲突里的索引用 tm.py index 重建）")
    return f"git rebase {tracking_ref(remote, branch)} 失败：\n" + quiet_err(r)

def reindex_after_pull(tag):
    """索引是派生文件，.gitattributes 让它在拉取时按 union 合并（两边的行都留下，不报冲突），拉完在这里按卡片重算并提交。"""
    TOUCHED.clear(); rebuild_index()
    changed = [r for r in dirty_paths() if r == "INDEX.md" or re.fullmatch(r"memory/[a-z]+/INDEX\.md", r)]
    if changed:
        try: git_commit("index - by tm.py（sync 拉取后重建）", True, paths=changed)
        except GitFail as e: die(f"{tag} 失败：拉取后重建索引提交失败：{e}", 4)

def do_sync(auto=False):
    """先拉后推。不加 tm.py 的写锁之外的任何东西；失败退出码 4（本地提交都还在）。"""
    tag = "自动同步" if auto else "sync"
    if not shutil.which("git"): die(GIT_SETUP_HINT, 4)
    if not (ROOT / ".git").exists() or git("rev-parse", "--is-inside-work-tree").stdout.strip() != "true":
        die(f"{tag}：请先运行 python3 tools/tm.py setup --remote <私有仓地址> 初始化同步", 4)
    with locked():
        dirty = dirty_paths()
        if dirty:
            die(f"{tag} 拒绝：工作区有未提交的改动（{len(dirty)} 个）：\n" + "\n".join("    " + x for x in dirty[:10]) +
                ("\n    ……" if len(dirty) > 10 else "") +
                "\n任务卡改动用 python3 tools/tm.py commit --as <bot名> 提交；任务以外的文件不是你的就别动，"
                "找改它的人提交或说明；确实要提交的写路径：tm.py commit --as <bot名> <路径>", 4)
        # 不用 --short：有同名 tag 时它会给出 "heads/main"，推送就落到 refs/heads/heads/main
        branch = git("symbolic-ref", "-q", "HEAD").stdout.strip().removeprefix("refs/heads/")
        if not branch: die(f"{tag} 拒绝：现在不在任何分支上（detached HEAD），先 git switch 到分支", 4)
        remote = git("config", f"branch.{branch}.remote").stdout.strip() or "origin"
        if git("remote", "get-url", remote).returncode: die(f"{tag} 拒绝：没有远程 {remote}", 4)
        if not setup_allows_remote(remote):
            die(f"{tag} 拒绝：公开模板副本须先用 setup；请核对实际抓取和推送地址，配置自己的私有远端或用 --no-remote 本机使用", 4)
        err = pull_rebase(remote, branch)
        if err: die(f"{tag} 失败：{err}", 4)
        reindex_after_pull(tag)
        for attempt in (1, 2):
            if git("rev-parse", "-q", "--verify", tracking_ref(remote, branch)).returncode == 0 and \
               git("rev-list", "--count", f"{tracking_ref(remote, branch)}..HEAD").stdout.strip() == "0":
                print(f"{tag}：已和 {remote}/{branch} 一致（{git('rev-parse', '--short', 'HEAD').stdout.strip()}），没有要推的")
                return
            r = git_net("push", remote, f"HEAD:refs/heads/{branch}")   # 普通推送，绝不 --force
            if r.returncode == 0:
                fetch_branch(remote, branch)   # 让 origin/<分支> 跟上，之后 rev-list 准确
                print(f"{tag}：已推到 {remote}/{branch}（{git('rev-parse', '--short', 'HEAD').stdout.strip()}）")
                return
            if attempt == 2: break
            err = pull_rebase(remote, branch)   # 推被拒（多半是别人刚推过）：再拉一次重试
            if err: die(f"{tag} 失败：推送被拒，重新拉取时又出错：{err}", 4)
            reindex_after_pull(tag)
        die(f"{tag} 失败：拉过一次重试推送仍被拒，没有强推，本地提交都还在：\n" + quiet_err(r) +
            "\n过一会儿再跑 tm.py sync；一直不行就把报错发给记录助手", 4)

def cmd_sync(a):
    do_sync()

def cmd_find(a):
    """只读、不加锁、低输出。已知 ID 直接定位；否则在头部 id/标题/next/kb/workdir（--body 时全文）里找，所有关键词都要命中。"""
    terms = [t.lower() for t in a.terms]
    owner = getattr(a, "owner", None)
    if getattr(a, "mine", False): owner = a.who or default_who()
    names = aliases(owner) if owner else None      # 改名后 owner 是曾用名的也算
    dom = getattr(a, "domain", None)
    if dom and dom not in DOMAINS: die(f"domain 只能是 {', '.join(DOMAINS)}")
    exact = [p for t in a.terms for p in all_copies(resolve_id(t))] if len(a.terms) == 1 else []
    hits = []
    if exact:
        for p in exact:
            try: hits.append((p, parse(p.read_bytes().decode("utf-8"), p.name)[0]))
            except (ValueError, OSError, UnicodeDecodeError): hits.append((p, {"id": p.stem, "status": "坏文件"}))
    else:
        kinds = ("active", "archive") if a.all else (("archive",) if a.archived else ("active",))
        for kind in kinds:
            for p, h in rows(kind, dom, warn=False):
                if names is not None and h.get("owner") not in names: continue
                hay = " ".join([p.stem, h.get("id", ""), h.get("title", ""), h.get("next", ""), h.get("kb", ""), h.get("workdir", ""), h.get("owner", "")])
                if a.body:
                    try: hay += " " + p.read_bytes().decode("utf-8")
                    except (OSError, UnicodeDecodeError): pass
                if all(t in hay.lower() for t in terms): hits.append((p, h))
    if not hits:
        print("没找到" + ("" if a.all or a.body else "（可加 --all 含归档、--body 搜全文）"), file=sys.stderr); sys.exit(1)
    for p, h in hits[:a.limit]:
        st = h.get("status", "") + ("（迁移未核对）" if h.get("migration_status") == "pending" else "")
        print("\t".join([h.get("id", p.stem), dom_of(p), h.get("title", ""), st, h.get("owner", ""), p.relative_to(ROOT).as_posix()]))
    if len(hits) > a.limit: print(f"……还有 {len(hits) - a.limit} 条，加关键词缩小范围或 --limit", file=sys.stderr)


# ---------------------------------------------------------------------------
# 0.1.0 核心命令：new / write / status / find / brief / claim / flag / archive（+ setup）
# ---------------------------------------------------------------------------

def default_who():
    """单聊模式（setup --mode solo）下 --as 可省，用设置里的名字。"""
    return CONFIG.get("name") if CONFIG.get("mode") == "solo" else None

def section_name(raw):
    name = SECTION_ALIASES.get(raw.strip().lower(), raw.strip())
    allowed = SECTIONS + EXTRA_SECTIONS
    if name not in allowed:
        die(f"不认识的小节「{raw}」。可写：{'、'.join(allowed)}；英文别名：{', '.join(sorted(SECTION_ALIASES))}")
    return name

def status_name(raw):
    return STATUS_ALIASES.get(raw.strip().lower(), raw.strip())

def source_note(a):
    """原文出处（可选）：客户端、会话、消息 id。"""
    parts = [(k, getattr(a, attr, None)) for k, attr in (("客户端", "client"), ("会话", "session"), ("消息", "msg_id"))]
    parts = [(k, v.strip()) for k, v in parts if v and v.strip()]
    for k, v in parts:
        if "\n" in v or len(v) > 200: die(f"出处字段「{k}」必须是单行、200 字以内")
    return "，".join(f"{k} {v}" for k, v in parts)

def read_content(a):
    text = normalize_text(" ".join(a.text)).strip() if a.text and a.text != ["-"] else ""
    if not text and (not a.text or a.text == ["-"]):
        if sys.stdin.isatty(): die("内容写在命令最后（加引号），或从标准输入传入：tm.py write <卡> <小节> < 文件")
        text = normalize_text(sys.stdin.read()).strip()
    if not text: die("内容不能为空")
    return text

def pending_flags(tid):
    p = ROOT / "待同步变更.md"
    if not p.exists(): return []
    lines = (line.split("｜", 4) for line in p.read_text(encoding="utf-8").splitlines())
    # Claim notices target the previous owner. This view shows reminders for the current owner.
    return ["｜".join(parts) for parts in lines
            if len(parts) == 5 and parts[0].startswith("- [ ]") and parts[1] != "接手" and parts[3] == tid]

def setup_allows_remote(remote):
    if PUBLIC_TEMPLATE.is_file():
        return False
    cfg = read_local_config()
    expected = cfg.get("remote")
    if expected and not setup_remote_matches(remote, expected):
        return False
    source = cfg.get("template_source")
    if source:
        urls = git("remote", "get-url", "--all", remote).stdout.splitlines()
        urls += git("remote", "get-url", "--push", "--all", remote).stdout.splitlines()
        if any(remote_identity(url) == remote_identity(source) for url in urls):
            return False
    return True


def has_remote():
    branch = git("symbolic-ref", "-q", "HEAD").stdout.strip().removeprefix("refs/heads/")
    remote = (git("config", f"branch.{branch}.remote").stdout.strip() if branch else "") or "origin"
    return git("remote", "get-url", remote).returncode == 0

def auto_sync(kind):
    """核心写命令（kind=write）写完后自动 sync：失败照 sync 的规矩报错、退出码 4，不静默。
    读命令（kind=read，brief/find）先尽量拉一次：失败只提醒，照样输出本机数据。TM_SYNC=0 全关。"""
    if os.environ.get("TM_SYNC") == "0" or GIT_MODE == "off" or not (ROOT / ".git").exists(): return
    if not has_remote():
        if kind == "write": print("提醒：本仓库没配远程，已提交但没同步（tm.py setup --remote <地址> 配好后自动同步）", file=sys.stderr)
        return
    if kind == "write": return do_sync(auto=True)
    try: do_sync(auto=True)
    except SystemExit: print("（同步没成功，下面是本机数据）", file=sys.stderr)

def report_check(tid):
    errors, warnings = task_problems(tid)
    for x in errors: print("检查错误：" + x, file=sys.stderr)
    print(f"检查：错误 {len(errors)}，警告 {len(warnings)}" + ("（详情 tm.py check --task " + tid + "）" if warnings else ""), file=sys.stderr)
    return errors

def cmd_write(a):
    name = section_name(a.section)
    content = read_content(a)
    src = source_note(a)
    if name not in ("进展记录", "用户决定") and src: die("出处字段只用于「进展记录」「用户决定」")
    with locked():
        p = find(a.id); head, body = load(p); note = guard(head, a.who)
        if head.get("record_type") == "light" and name in ("已排除", "用户决定", "接手必读", "可复用经验"):
            die(f"轻卡不支持「{name}」，请先运行 tm.py upgrade {a.id} --as {a.who}")
        if name == "用户决定" and not (a.reason or "").strip():
            die("拒绝：写「用户决定」必须带 --reason 理由（用户为什么这么定 / 依据哪句话）")
        if name == "用户决定" and "\n" in content: die("一条用户决定写一行原话；多条分开写")
        before_errors = schema_problems(head, body, False)[0]
        if "state_updated" not in head:   # 旧卡第一次 write：从上次写入时间起算，不立刻误报
            head["state_updated"] = head.get("updated", NOW()); head["logs_since_state"] = "0"
        if name == "进展记录":
            if problem := scope_problem(head, content): die(problem)
            if head.get("record_type") or a.evidence:
                topic = a.topic or head.get("title", "")
                if not topic.strip() or DAILY_SUMMARY.fullmatch(topic.strip()): die("日志主题必须对应一个独立交付物")
                if not (a.evidence or "").strip(): die("记进展要带 --evidence 依据（命令、文件、截图位置或用户原话出处）")
                date = dt.date.today().isoformat()
                record = {"date": date, "task_id": a.id, "topic": topic, "evidence": a.evidence,
                          "verification": a.verification, "text": content, "author": a.who}
                for k, attr in (("source_client", "client"), ("source_session", "session"), ("source_message", "msg_id")):
                    if (getattr(a, attr, None) or "").strip(): record[k] = getattr(a, attr).strip()
                refuse_sensitive("\n".join(record.values()))
                previous = section_text(body, "进展记录")
                dates = re.findall(r"(?m)^#### (\d{4}-\d{2}-\d{2})$", previous)
                if not dates or dates[-1] != date: previous = previous.rstrip() + f"\n\n#### {date}\n"
                body = replace_section(body, "进展记录", previous.rstrip() + "\n" + LOG_PREFIX + json.dumps(record, ensure_ascii=False))
            else:
                body = append_section(body, "进展记录", f"- {NOW()} {a.who}：{content}" + (f"（出处：{src}）" if src else ""))
        elif name == "用户决定":
            line = f"- {NOW()}｜{a.kind}｜{content}｜理由：{a.reason.strip()}" + (f"｜出处：{src}" if src else "") + f"（{a.who} 记录）"
            body = append_section(body, "用户决定", line, drop_placeholder=True)
        else:
            if V2_MARKER in body and name in ("目标与完成标准", "已确认事实", "推测与待验证", "结论") and "\n" not in content:
                content = re.sub(r"^(?:[-*]|\d+[.、)])\s*", "", content)   # 新格式卡这几节写进「当前状态」的一行，去掉列表符
            body = set_task_section(body, name, content)
            if name == "下一步" and V2_MARKER not in body:   # 旧格式卡：头部 next 跟「下一步」第一行
                first = next((re.sub(r"^(?:[-*]|\d+[.、)])\s*", "", l.strip()) for l in content.splitlines() if l.strip()), "")
                if first: head["next"] = first[:60].rstrip()
        new_errors = [x for x in schema_problems(head, body, False)[0] if x not in before_errors]
        if new_errors: die("拒绝：写完卡片格式会坏（文件没改）：" + "；".join(new_errors))
        touch(head, a.who)
        write(p, head, body, f"write {a.id} by {a.who}（{name}）", key=name == "用户决定", who=a.who, note=note)
    print(f"已写 {a.id}「{name}」" + ("（追加）" if name in APPEND_SECTIONS else "（整节覆盖）"))
    report_check(a.id)
    if name == "进展记录":
        tip = stale_reminder(load(find(a.id))[0])
        if tip: print(tip, file=sys.stderr)
    for line in pending_flags(a.id)[:3]: print("待处理提醒：" + line[6:], file=sys.stderr)
    auto_sync("write")

STATUS_KEYS = ("status", "owner", "tags", "next", "blocked_by", "kb", "workdir", "title", "host")

def cmd_status(a):
    if not a.kv: die("用法：tm.py status <卡> --as <bot> key=value ...（可改：" + "、".join(STATUS_KEYS) + "）")
    with locked():
        p = find(a.id); head, body = load(p); note = guard(head, a.who)
        if a.expect_version and a.expect_version != state_version(p):
            die("任务版本已变化，请重新 tm.py brief 取最新 state_version 后再改")
        changes = {}
        for kv in a.kv:
            if "=" not in kv: die(f"格式是 key=value：{kv}")
            k, v = kv.split("=", 1); k = k.strip(); v = v.strip()
            if k not in STATUS_KEYS: die(f"{k} 不能用 status 改；可改：{'、'.join(STATUS_KEYS)}")
            if "\n" in v or len(v) > 200: die(f"{k} 的值必须是单行、200 字以内")
            if k == "status":
                v = status_name(v)
                if v in ("已完成", "已取消", "已合并"):
                    die(f"完成/取消/合并用 tm.py archive {a.id} --as {a.who} --result done|cancelled|merged")
                if v not in FIELD_STATUS: die(f"status 只能是 {'|'.join(FIELD_STATUS)}（英文 active|waiting|ready）")
            if k == "owner" and not re.fullmatch(r"[^\s,，|｜]{1,40}", v): die("owner 是一个 bot 名（不含空格、逗号）")
            if k == "tags":
                tags = [t.strip() for t in re.split(r"[,，]", v) if t.strip()]
                if any(not re.fullmatch(r"[\w㐀-鿿.-]{1,30}", t) for t in tags): die("标签用逗号分隔，每个 1–30 个字（字母、数字、中文、. -）")
                v = ",".join(dict.fromkeys(tags))
            if k == "title":
                if not v: die("标题不能为空")
                if DAILY_SUMMARY.fullmatch(v): die("日期汇总请拆成独立任务卡")
            if k in ("next", "host") and not v: die(f"{k} 不能为空")
            if k in PATH_FIELDS: v = portable_path(v) or "无"
            if k == "blocked_by" and not v: v = "无"
            changes[k] = v
        if changes.get("status") == "待接手" and head.get("record_type") == "light":
            die(f"轻卡不能标为待接手，请先运行 tm.py upgrade {a.id} --as {a.who}")
        if "status" in changes and changes["status"] != head.get("status") and head.get("record_type") and not a.expect_version:
            die("改状态要带 --expect-version：取 tm.py brief <卡> 第一行的 state_version")
        key = False
        for k, v in changes.items():
            if k == "status" and v != head.get("status"): key = True
            if k == "owner" and v != head.get("owner"):
                key = True
                body = append_section(body, "进展记录", f"- {NOW()} 负责人 {head.get('owner') or '（无）'} → {v}（{a.who} 指派）")
                if head.get("owner"): head["claimed_from"] = head["owner"]
            head[k] = v
            if k == "next" and V2_MARKER in body: body = set_state_value(body, "下一步", v)
        if head.get("status") == "待接手" and key:
            sync_state_next(head, body)
            probs = handoff_problems(head, body)
            if probs: refuse_handoff(a.id, probs, "改成待接手")
        touch(head, a.who)
        write(p, head, body, f"status {a.id} by {a.who}（{'、'.join(changes)}）", key=key, who=a.who, note=note)
    print(f"已改 {a.id}：" + "，".join(f"{k}={v}" for k, v in changes.items()))
    auto_sync("write")

def cmd_brief(a):
    """开工概况：先尽量同步一次；给 ID 输出 state_version + 当前状态 + 接手必读；不给 ID 或 --json 输出看板 JSON（原 board）。"""
    if a.decisions and (not a.id or a.json or a.all):
        die("用法：tm.py brief <ID> --decisions")
    auto_sync("read")
    if a.json or not a.id: return cmd_board(a)
    brief_text(a)

def cmd_claim(a):
    """直接接手：不用对方先交出，也不用 --force/--reason。记一笔「由 A 接手自 B」并 flag 原负责人；
    之后原负责人再写会被拒（guard 看 claimed_from）。"""
    with locked():
        p = find(a.id); head, body = load(p)
        old = head.get("owner", "")
        if old and (old == a.who or old in aliases(a.who)) and head.get("status") != "待接手":
            print(f"{a.id} 的负责人已经是 {a.who}，没有改动"); return
        if head.get("record_type") == "light":
            die(f"轻卡不能接手，请由负责人先运行 tm.py upgrade {a.id} --as <负责人>")
        taking = bool(old and old != a.who and old not in aliases(a.who))
        probs = handoff_problems(head, body) if taking else []
        reason = (a.reason or "").strip()
        if reason: refuse_sensitive(reason)
        head["owner"] = a.who
        if head.get("status") == "待接手":
            head["status"] = "进行中"
        if taking: head["claimed_from"] = old
        touch(head, a.who)
        line = (f"- {NOW()} 由 {a.who} 接手自 {old}" if taking else f"- {NOW()} 交接：{old or '（无）'} → {a.who}") + (f"（原因：{reason}）" if reason else "")
        body = append_section(body, "进展记录", line)
        if taking:
            append_flag(a.who, a.id, "接手", f"{a.id} 已由 {a.who} 接手自 {old}；{old} 之后要补充请 flag，要拿回请 claim" + (f"；原因：{reason}" if reason else ""))
        write(p, head, body, f"claim {a.id} by {a.who}", key=True, action="claim", who=a.who,
              note=f"接手自 {old}" + (f"：{reason}" if reason else "") if taking else "")
    print(f"已接手 {a.id}" + (f"（原负责人 {old}，已 flag 提醒对方）" if taking else ""))
    if probs:
        print("接手后先补齐（不阻挡接手）：\n  - " + "\n  - ".join(probs), file=sys.stderr)
    auto_sync("write")

def cmd_flag(a):
    words = list(a.text)
    task = a.task
    if not task and words and (TASK_ID.fullmatch(words[0]) or resolve_id(words[0]) != words[0]):
        task = resolve_id(words.pop(0))
    text = " ".join(words).strip()
    if not text: die("用法：tm.py flag <卡> --as <bot> \"要提醒负责人的话\"")
    refuse_sensitive(text)
    owner = ""
    if task:
        copies = all_copies(task)
        if not copies: die("找不到任务 " + task)
        owner = load(copies[0])[0].get("owner", "")
    with locked():
        try: append_flag(a.who, task, a.kind, (f"@{owner} " if owner and a.kind == "提醒" else "") + text)
        except OSError as e: die(f"写入失败：{e}")
        audit("flag", task, a.who, owner, a.kind)
        finish(f"flag {task or '-'} by {a.who}（{a.kind}）", True)
    if a.kind == "提醒": print(f"已提醒 {owner or '记录助手'}" + (f"（{task}）" if task else ""))
    auto_sync("write")


def remote_has_credentials(remote):
    if remote.lower().startswith(("http://", "https://", "ssh://", "file://")):
        try:
            parsed = urlsplit(remote)
        except ValueError:
            return True
        return bool(parsed.password is not None or (parsed.scheme != "ssh" and parsed.username is not None)
                    or parsed.query or parsed.fragment)
    return False


def local_remote_path(remote):
    if any(char in remote for char in ("\0", "\r", "\n")):
        return None
    if remote.lower().startswith("file://"):
        try:
            parsed = urlsplit(remote)
        except ValueError:
            return None
        if parsed.netloc.lower() not in ("", "localhost") or remote_has_credentials(remote):
            return None
        remote = unquote(parsed.path)
        if remote.startswith("/") and WINDOWS_DRIVE_PATH.match(remote[1:]):
            remote = remote[1:]
    if remote and not any(char in remote for char in ("\0", "\r", "\n")):
        if remote.startswith("/") or WINDOWS_DRIVE_PATH.match(remote):
            return remote
    return None


def validate_setup_remote(remote):
    if remote_has_credentials(remote):
        die("远端地址里不要带凭据或查询参数；使用 Git 自己的凭据配置")
    if local_remote_path(remote) is None and not re.fullmatch(r"(?:https://|ssh://|git@)[^\s]+", remote):
        die("远端地址格式不对（https://… / SSH 地址 / 本地路径）")


def remote_identity(remote):
    local = local_remote_path(remote)
    if local is not None:
        if WINDOWS_DRIVE_PATH.match(local) and os.name != "nt":
            return ntpath.normcase(ntpath.normpath(local))
        return os.path.normcase(str(Path(local).resolve()))
    return remote.rstrip("/").removesuffix(".git")


def setup_remote_matches(name, address):
    fetch = git("remote", "get-url", "--all", name).stdout.splitlines()
    push = git("remote", "get-url", "--push", "--all", name).stdout.splitlines()
    if len(fetch) != 1 or len(push) != 1:
        return False
    for url in (*fetch, *push):
        if url == address:
            continue
        if (local_remote_path(address) is None or local_remote_path(url) is None
                or remote_identity(url) != remote_identity(address)):
            return False
    return True


def tracked_public_marker():
    result = git("show", f"HEAD:{PUBLIC_TEMPLATE.name}")
    return result.stdout if result.returncode == 0 else None


def detach_public_template(in_git):
    tracked_marker = tracked_public_marker() if in_git else None
    marker = PUBLIC_TEMPLATE.read_text(encoding="utf-8") if PUBLIC_TEMPLATE.is_file() else tracked_marker
    PUBLIC_TEMPLATE.unlink(missing_ok=True)
    if tracked_marker is not None:
        result = git("commit", "-q", "-m", "setup detach public template", "--only", "--", PUBLIC_TEMPLATE.name)
        if result.returncode:
            atomic_write(PUBLIC_TEMPLATE, marker)
            die("提交模板标记删除失败；标记已恢复，请重跑 setup", 3)


SETUP_AI_EN = ('Ask your AI to follow SETUP.md and set up the workspace in 3–4 questions: language, solo or bot, '
               'local use or a private remote, and whether to print the role pointer. Reply "all defaults" to finish in one step.')
SETUP_AI_ZH = "请 AI 按 SETUP.md 用 3–4 个问题完成设置：语言、单人或多岗、纯本地或私有远端、是否输出短岗位指针。答「全默认」即可一次配好。"


def cmd_setup(a):
    """首次使用：语言、AI 根目录、GitHub 远端、bot 或单聊模式。设置写 .tm-local.json（本机，不进 git）。"""
    cfg = read_local_config()
    original_cfg = dict(cfg)
    if a.show:
        print(json.dumps(cfg, ensure_ascii=False, indent=2) if cfg else "（还没 setup）"); return
    supplied = any(value is not None for value in (a.lang, a.mode, a.name, a.ai_root, a.remote)) or a.no_remote
    ask = sys.stdin.isatty() and not a.yes and not supplied
    def pick(value, key, prompt, default):
        if value is not None: return value
        if ask:
            got = input(f"{prompt} [{cfg.get(key, default)}]: ").strip()
            return got or cfg.get(key, default)
        return cfg.get(key, default)
    lang = pick(a.lang, "lang", "语言 Language (zh/en)", "zh")
    if lang not in ("zh", "en"): die("语言只能是 zh 或 en")
    mode = pick(a.mode, "mode", "模式 Mode (bot=多个 bot 共用 / solo=单聊一个人用)", "bot")
    if mode not in ("bot", "solo"): die("模式只能是 bot 或 solo")
    name = pick(a.name, "name", "单聊模式下你的名字 Your name", "我") if mode == "solo" else cfg.get("name")
    if mode == "solo" and (not name or not re.fullmatch(r"[^\s,，|｜]{1,40}", name)): die("名字不能为空、不含空格")
    ai_root = pick(a.ai_root, "ai_root", "AI 根目录 AI root（仓库的上一级）", str(ROOT.resolve().parent))
    ai_path = Path(ai_root).expanduser()
    if not ai_path.is_absolute(): die("AI 根目录要写绝对路径")
    has_git = bool(shutil.which("git"))
    in_git = (ROOT / ".git").exists()
    inherited = git("remote", "get-url", "origin").stdout.strip() if in_git else ""
    template = PUBLIC_TEMPLATE.is_file() or (in_git and has_git and tracked_public_marker() is not None)
    # Keep the original source across retries even if origin was changed before setup failed.
    saved_source = git("config", "--local", "tm.templateSource").stdout.strip() if template and in_git else ""
    template_source = cfg.get("template_source") or saved_source or (inherited if template and not cfg.get("remote") else "")
    if not a.no_remote and a.remote is None and not template and inherited and "remote" not in cfg:
        validate_setup_remote(inherited)
    remote_default = cfg.get("remote", "" if template else inherited)
    remote_prompt = "私有远端地址 / Private remote URL"
    if remote_default:
        remote_prompt += "（回车保留当前，改纯本地用 --no-remote / Enter to keep; use --no-remote for local use）"
    else:
        remote_prompt += "（留空只在本机使用 / blank for local use）"
    remote = "" if a.no_remote else pick(a.remote, "remote", remote_prompt, remote_default)
    if remote:
        validate_setup_remote(remote)
        if template_source and remote_identity(remote) == remote_identity(template_source):
            die("公开模板源不能作为任务远端；请用自己的私有仓库或 --no-remote")
    if not has_git and (remote or (in_git and template)):
        die(GIT_SETUP_HINT)
    cfg.update(lang=lang, mode=mode, ai_root=str(ai_path))
    if mode == "solo": cfg["name"] = name
    else: cfg.pop("name", None)
    if remote: cfg["remote"] = remote
    else: cfg.pop("remote", None)
    # 记住公开模板来源，避免稍后被重新选为任务远端；带凭据的旧 URL 不写入设置。
    if template_source and not remote_has_credentials(template_source):
        cfg["template_source"] = template_source
    with locked():
        current_origin = git("remote", "get-url", "origin").stdout.strip() if in_git else ""
        if read_local_config() != original_cfg or current_origin != inherited or in_git != (ROOT / ".git").exists():
            die("本机设置已改变，请重新运行 setup")
        if remote and not in_git:
            if git("init", "-q", "-b", "main").returncode:
                die("git init 失败，请检查目录和 Git 设置")
            in_git = True
        if template and in_git and template_source and not saved_source and not remote_has_credentials(template_source):
            if git("config", "--local", "tm.templateSource", template_source).returncode:
                die("记录公开模板来源失败，请检查本机 Git 设置")
        if not remote and inherited:
            if git("remote", "remove", "origin").returncode:
                die("去掉 origin 失败，请检查本机 Git 设置")
        if remote and not setup_remote_matches("origin", remote):
            has = git("remote", "get-url", "origin")
            args = ("config", "--local", "--replace-all", "remote.origin.url", remote) if has.returncode == 0 else ("remote", "add", "origin", remote)
            if git(*args).returncode:
                die("配置远端失败，请检查本机 Git 设置")
            if git("config", "--local", "--get-all", "remote.origin.pushurl").returncode == 0:
                if git("config", "--local", "--unset-all", "remote.origin.pushurl").returncode:
                    die("清除旧推送地址失败，请检查本机 Git 设置")
        if remote and not setup_remote_matches("origin", remote):
            die("实际抓取或推送地址与设置不符；请检查 Git 的 URL 重写设置")
        if remote and git("rev-parse", "--verify", "HEAD").returncode:
            try:
                git_commit("setup initial task workspace", True, paths=SETUP_FILES, force=True)
            except GitFail:
                die("首提交失败，请检查本机 Git 设置后重跑 setup", 3)
            if git("rev-parse", "--verify", "HEAD").returncode:
                die("首提交失败：没有找到任务仓文件", 3)
        try:
            atomic_write(LOCAL_CONFIG, json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
            if template:
                detach_public_template(in_git)
        except OSError:
            die("写入本机设置或移除模板标记失败，请检查目录权限后重跑 setup")
    TOUCHED.discard(LOCAL_CONFIG)
    warn_root = "" if ai_path.is_dir() else ("（目录还不存在）" if lang == "zh" else " (does not exist yet)")
    if lang == "en":
        print(f"Saved {LOCAL_CONFIG.name}: mode={mode}" + (f", name={name}" if mode == "solo" else "") +
              f", ai_root={ai_path}{warn_root}" + (f", remote=origin → {remote}" if remote else (", local commits only" if in_git and has_git else ", local files only")))
        print("Next: python3 tools/tm.py new --domain misc --slug hello --title \"First task\" --owner " +
              (name if mode == "solo" else "<bot>") + "   (see README.md)")
        print("For persistent instructions, use the role pointer in SETUP.md and keep existing permission boundaries.")
        print(SETUP_AI_EN)
    else:
        print(f"已保存 {LOCAL_CONFIG.name}：模式 {mode}" + (f"，名字 {name}（--as 可省）" if mode == "solo" else "（每条写命令带 --as <bot名>）") +
              f"，AI 根目录 {ai_path}{warn_root}" + (f"，远端 origin → {remote}" if remote else "，未配远端（只在本机提交）" if in_git and has_git else "，未配远端（只保存在本机文件）"))
        print("下一步：python3 tools/tm.py new --domain misc --slug hello --title \"第一张卡\" --owner " +
              (name if mode == "solo" else "<bot名>") + "（详见 README.md）")
        print("常驻指令的岗位指针见 SETUP.md，保留既有权限边界。")
        print(SETUP_AI_ZH)

CORE_HELP = """核心命令（日常只用这 8 个）：
  new      建卡
  write    写任意小节：进展记录、用户决定只追加（自带时间、署名）；其余整节覆盖；写完自动检查、提交、同步
  status   改头部字段（状态、负责人、标签、next、blocked_by、kb、workdir、标题），值会校验
  find     找卡（关键词、--mine、--owner、--domain、--all）
  brief    开工概况：state_version + 当前状态 + 接手必读；不给卡或加 --json 输出看板
  claim    直接接手（不用对方先交出）；自动记一笔并提醒原负责人
  flag     不是负责人时提醒负责人
  archive  归档（done / cancelled / merged）
首次使用：setup（语言、AI 根目录、GitHub 远端、bot 或单聊模式）
其他命令：check sync index commit upgrade move repair path agent-doc
小节和状态都认英文别名（中文为准），见 tm.py write -h、tm.py status -h。"""

WHO_HELP = "你的 bot 名（中文，如 示例助手）；单聊模式（setup --mode solo）可省"
SOURCE_ARGS = (("--client", "原文出处：客户端（如 Claude Code、Codex）"), ("--session", "原文出处：会话 id 或标题"),
               ("--msg-id", "原文出处：消息 id"))

def add_who(s, required=True):
    s.add_argument("--as", dest="who", default=None, help=WHO_HELP if required else "你的 bot 名")
    s.set_defaults(_who_required=required)

def run_cli():
    ap = argparse.ArgumentParser(prog="tm.py", description="tm.py — 多个 AI 共用的任务卡工具（只用标准库）。\n\n" + CORE_HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="详细说明：tools/tm.py速查手册.md；卡片格式：rules/schema-v1.md")
    sp = ap.add_subparsers(dest="cmd", required=True, metavar="<命令>")
    hidden = argparse.SUPPRESS
    raw = argparse.RawDescriptionHelpFormatter
    # ---- 8 个核心命令 ----
    s = sp.add_parser("new", help="建卡", formatter_class=raw, description="建一张任务卡（默认标准卡；小事 --type light）。\n"
                      "例：tm.py new --domain misc --slug hello --title \"第一张卡\" --owner 示例助手")
    s.add_argument("--domain", required=True, help="领域代号：" + " ".join(DOMAINS)); s.add_argument("--slug", required=True, help="英文短名（小写字母、数字、-）")
    s.add_argument("--title", required=True, help="标题（单行）"); s.add_argument("--owner", default=None, help="负责人 bot 名；单聊模式可省")
    s.add_argument("--kb", help="对应知识库文件"); s.add_argument("--start", help="开工日期 YYYYMMDD（默认今天）")
    s.add_argument("--workdir", help="大文件/日志目录（自动写成 <AI根目录>/... 写法）")
    s.add_argument("--type", dest="record_type", choices=("light", "standard"), default="standard", help="light=一两次会话能做完的小事")
    s.add_argument("--goal", help="顺手填「目标」")
    s.add_argument("--legacy-path", action="store_true", help="文件名用 <ID>.md（只给仍按旧文件名读取的调用方）")
    s = sp.add_parser("write", help="写任意小节（追加还是覆盖由小节决定）", formatter_class=raw, description=
        "写任务卡的一个小节。追加还是覆盖由小节决定，不用选：\n"
        "  只追加（自动带时间、署名）：进展记录(progress)、用户决定(decision，必须带 --reason)\n"
        "  整节覆盖：当前状态(state)、下一步(next)、接手必读(handover)，以及 已排除(excluded) 目标与完成标准(goal)\n"
        "            已确认事实(facts) 推测与待验证(hypotheses) 结论(conclusion)；可复用经验(lessons) 并入已排除\n"
        "写完自动：格式检查（新增格式错误就拒写）→ git 提交 → 同步（先拉后推；失败报错、退出码 4，本地提交保留）。\n"
        f"「当前状态」「下一步」超过 {STALE_LOGS} 条进展或 {STALE_HOURS} 小时没更新，记进展时会提醒。\n"
        "内容写在最后（加引号）；多行内容从标准输入传：tm.py write <卡> 当前状态 --as <bot> < 文件\n"
        "例：tm.py write misc-20261208-hello 进展记录 --as 示例助手 --evidence \"ping 结果\" \"已连通\"\n"
        "    tm.py write misc-20261208-hello 用户决定 --as 示例助手 --reason \"用户说先省钱\" \"先用免费版\"")
    s.add_argument("id", help="卡片 ID（或文件名）"); s.add_argument("section", metavar="小节", help="小节名（中文或英文别名）")
    s.add_argument("text", nargs="*", metavar="内容", help="内容；省略或写 - 时从标准输入读")
    add_who(s)
    s.add_argument("--evidence", help="进展记录：依据（命令、文件、截图位置或原话出处；类型化新卡必填）")
    s.add_argument("--verification", choices=LOG_VERIFICATION, default="待验证", help="进展记录：验证状态（默认 待验证）")
    s.add_argument("--topic", help="进展记录：主题（默认卡片标题）")
    s.add_argument("--reason", help="用户决定：理由（必填）")
    s.add_argument("--kind", choices=["新增", "修改", "撤回"], default="新增", help="用户决定：新增/修改/撤回（默认 新增）")
    for flag, h in SOURCE_ARGS: s.add_argument(flag, dest=flag[2:].replace("-", "_"), help=h)
    s = sp.add_parser("status", help="改头部字段（值会校验）", formatter_class=raw, description=
        "改卡片头部字段：key=value，可一次多个。\n"
        "  status   进行中|等用户|待接手（英文 active|waiting|ready）；完成/取消/合并用 archive；\n"
        "           类型化卡改 status 要带 --expect-version（取 brief 第一行的 state_version）\n"
        "  owner    指派给别的 bot（记进展、原负责人之后再写会被拒）\n"
        "  tags     逗号分隔的标签；next / blocked_by / title / host 单行；kb / workdir 自动写成 <AI根目录>/...\n"
        "例：tm.py status misc-20261208-hello --as 示例助手 --expect-version <v> status=waiting tags=nas,备份")
    s.add_argument("id"); s.add_argument("kv", nargs="*", metavar="key=value"); add_who(s)
    s.add_argument("--expect-version", help="brief 第一行的 state_version")
    s = sp.add_parser("find", help="找卡", formatter_class=raw, description=
        "找卡（只读）。关键词全部命中才列出；不给关键词就列出全部（再用条件过滤）。\n"
        "例：tm.py find 路由　　tm.py find --mine --as 示例助手　　tm.py find --domain net --all")
    s.add_argument("terms", nargs="*", metavar="关键词"); s.add_argument("--mine", action="store_true", help="只看负责人是自己的（配合 --as）")
    s.add_argument("--owner", help="只看这个负责人的"); s.add_argument("--domain", help="只看这个领域")
    s.add_argument("--archived", action="store_true", help="只搜归档"); s.add_argument("--all", action="store_true", help="进行中 + 归档")
    s.add_argument("--body", action="store_true", help="也搜正文"); s.add_argument("--limit", type=int, default=20)
    add_who(s, required=False)
    s = sp.add_parser("brief", help="开工概况（含 state_version）", formatter_class=raw, description=
        "开工概况（只读；有远端时先同步一次，失败照样输出本机数据）。\n"
        "  brief <卡>          第一行 state_version，然后负责人/状态/next、提醒、当前状态、接手必读、有效约束与必读决定\n"
        "  brief / brief --json [<卡>] [--all]  看板 JSON（每张卡的状态和 version）")
    s.add_argument("id", nargs="?"); s.add_argument("--json", action="store_true", help="输出看板 JSON")
    s.add_argument("--all", action="store_true", help="看板含归档")
    s.add_argument("--decisions", action="store_true", help="只查该卡已记录的用户决定及出处，支持归档卡")
    s = sp.add_parser("claim", help="直接接手", formatter_class=raw, description=
        "直接接手一张卡：负责人改成你；「待接手」转为「进行中」，其余状态保留。\n"
        "自动在进展记录写「由 你 接手自 原负责人」并 flag 原负责人；原负责人之后再 write 会被拒。\n"
        "卡片交接项不全时只提醒你补齐，不阻挡接手。例：tm.py claim misc-20261208-hello --as 设备助手")
    s.add_argument("id"); add_who(s); s.add_argument("--reason", help="可选：为什么接手（记进卡里）")
    s.add_argument("--force", action="store_true", help=hidden)
    s = sp.add_parser("flag", help="提醒负责人", formatter_class=raw, description=
        "不是负责人时，提醒负责人（写进 待同步变更.md；负责人 brief/write 这张卡时会看到）。\n"
        "例：tm.py flag misc-20261208-hello --as 记录助手 \"现状里的端口号已经改了\"")
    s.add_argument("text", nargs="+", metavar="卡与内容", help="先写卡 ID（可省），再写要提醒的话"); add_who(s); s.add_argument("--task", help=hidden)
    s.add_argument("--kind", choices=FLAG_KINDS, default="提醒", help="默认 提醒")
    s = sp.add_parser("archive", help="归档", formatter_class=raw, description=
        "归档：done（核对验收结论、阻碍和下一步；没有新用户决定可留空）/ cancelled / merged。\n"
        "例：tm.py archive misc-20261208-hello --as 示例助手 --result done")
    s.add_argument("id"); add_who(s); s.add_argument("--result", required=True, choices=["done", "cancelled", "merged"])
    s = sp.add_parser("setup", help="首次使用：语言、AI 根目录、远端、模式", formatter_class=raw, description=
        "首次使用设置（写 .tm-local.json，只在本机，不进 git）。不加参数且在终端里运行时逐项询问。\n"
        "公开模板首次留空会移除继承的 origin；重跑保留已配置的私有远端。\n"
        "--remote 指向你自己的私有仓库；--no-remote 只在本机使用，ZIP 无需 Git。\n"
        "例：tm.py setup --lang zh --mode solo --name 我 --no-remote\n"
        f"{SETUP_AI_ZH}\n{SETUP_AI_EN}")
    s.add_argument("--lang", choices=("zh", "en")); s.add_argument("--ai-root", help="AI 根目录（默认仓库上一级）")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--remote", help="GitHub 远端地址（SSH 或 https，不要带令牌）"); g.add_argument("--no-remote", action="store_true", help="去掉 origin，只在本机提交")
    s.add_argument("--mode", choices=("bot", "solo"))
    s.add_argument("--name", help="单聊模式下你的名字（--as 可省）"); s.add_argument("--yes", action="store_true", help="不询问，缺的用默认值")
    s.add_argument("--show", action="store_true", help="只显示当前设置")
    s = sp.add_parser("check", help="全库或单卡检查（write 写完会自动查这张卡）"); s.add_argument("--task"); s.add_argument("--strict", action="store_true", help="有警告也返回 1")
    sp.add_parser("sync", help="手动同步：先拉后推（write 写完会自动做）")
    # ---- 维护命令 ----
    s = sp.add_parser("upgrade", help="轻卡原地升级为标准卡"); s.add_argument("id"); add_who(s)
    s = sp.add_parser("move", help="跨领域转移，ID 不变"); s.add_argument("id"); s.add_argument("--to", required=True); add_who(s)
    s.add_argument("--reason", required=True)
    s = sp.add_parser("commit", help="补提交（写入退出码 3 时）"); s.add_argument("--as", dest="who"); s.add_argument("paths", nargs="*", help="另外要提交的路径（任务以外的文件只有写在这里才提交）")
    sp.add_parser("index", help="重建 INDEX.md")
    s = sp.add_parser("path", help="只读：输出卡片 workdir/kb 在本机的绝对路径"); s.add_argument("id"); s.add_argument("--field", choices=PATH_FIELDS, default="workdir")
    s = sp.add_parser("agent-doc", help="只读：输出岗位说明；agents/<短名>/AGENT.md 缺失时回退到 agents/COMMON.md")
    s.add_argument("who", metavar="短名或bot名")
    a, extra = ap.parse_known_args()
    # argparse 不认「选项后面再跟正文」：write <卡> 进展记录 --as x --evidence y "正文" 的正文接回去
    tail = {"write": "text", "flag": "text", "find": "terms", "status": "kv"}.get(a.cmd)
    if extra and tail and not any(x.startswith("-") and x != "-" and " " not in x for x in extra):
        setattr(a, tail, list(getattr(a, tail) or []) + extra); extra = []
    if extra: ap.error("unrecognized arguments: " + " ".join(extra))
    if getattr(a, "_who_required", False) and not a.who:
        a.who = default_who()
        if not a.who:
            print(f"tm.py {a.cmd}: 需要 --as <你的bot名>（单聊一个人用可先 tm.py setup --mode solo --name 你的名字）", file=sys.stderr); sys.exit(2)
    if a.cmd == "new" and not a.owner:
        a.owner = default_who()
        if not a.owner: print("tm.py new: 需要 --owner <bot名>（单聊模式可省）", file=sys.stderr); sys.exit(2)
    for key in ("id", "task"):
        value = getattr(a, key, None)
        if value:
            setattr(a, key, resolve_id(value))
    if a.cmd == "index":
        with locked(): finish("index - by tm.py", False)
    else:
        handler = "cmd_" + a.cmd.replace("-", "_")
        # 核心写命令自己同步（auto_sync）；TM_AUTOSYNC=1 只管旧命令名和维护命令
        autosync = os.environ.get("TM_AUTOSYNC") == "1" and a.cmd not in ("setup", "sync", *CORE_WRITES) and GIT_MODE != "off" and (ROOT / ".git").exists()
        before = git("rev-parse", "-q", "HEAD").stdout.strip() if autosync else ""
        globals()[handler](a)
        # 写入类命令真的产生了新提交才同步（只读命令、没变化的 index 不联网）；要在写锁放开后做
        if autosync and git("rev-parse", "-q", "HEAD").stdout.strip() != before: do_sync(auto=True)

CORE_WRITES = ("new", "write", "status", "claim", "flag", "archive")

def main():
    if os.name == "nt":
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        run_cli()
        sys.stdout.flush()
    except BrokenPipeError:
        # Interpreter shutdown may flush stdout again after a broken pipe.
        devnull = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(devnull, sys.stdout.fileno())
        finally:
            os.close(devnull)
        sys.exit(0)


if __name__ == "__main__":
    main()
