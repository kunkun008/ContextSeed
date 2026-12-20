"""kb_locale — 轻量双语词典（契约 2），纯标准库，零外部依赖。"""
from __future__ import annotations

__all__ = ["resolve_locale", "t", "_STRINGS"]

_STRINGS = {
    "zh": {
        "setup_knowledge": """
要不要让 AI 顺手整理一份长期知识库？
它把以后还用得上的偏好、决定和经验整理成笔记，换个对话或换个 AI 也能查到。

  1. 关闭（默认）：只记任务、进度和当时的决定，不整理知识库。以后想找偏好或经验，要回头翻任务记录。
  2. 从任务整理：我只从任务记录里挑内容整理，不读聊天记录。其他文件每次都要你同意才导入。
  3. 任务加指定资料：在第 2 种之上，你长期同意导入的资料可以持续整理，不用每次再问。没指定的不读。

三种都不影响任务记录，也不会在后台自己运行。开启后整理会多用一些 AI 额度。
以后随时能改。晚点开启，已有的任务记录还能补整理，没记下来的内容补不回来。改回关闭，已有笔记不会删除。
""",
        "setup_knowledge_choice": "请选择 1、2 或 3 [默认 1 关闭]：",
        "setup_knowledge_invalid": "没有这个选项，请输入 1、2 或 3，直接回车为关闭。",
        "setup_raw": "是否开启本机原文层（raw/）？开启后可以按锚点只读回查前后文。"
                     "若当前客户端没有内置适配器，可让 AI 对照 adapters/README.md 的 9 字段统一 JSONL 协议，找只读导出方案。",
        "setup_raw_choice": "原文层 [n/1 关闭，y/2 开启，默认 {default}]：",
        "setup_raw_invalid": "请输入 n、1、y 或 2，直接回车采用默认值。",
        "setup_noninteractive": "非交互终端不能直接套用默认值初始化。请先在对话里向用户确认长期知识库、原文层和接入范围（仅当前目录 / 仅指定项目 / 全局生效）。"
                                "其余项（协作方式、语言、私有 Git 同步、Obsidian 图谱、整理频率、禁记词）可按需自定义。"
                                "得到回复后再带 --yes、--knowledge 和 --raw 执行。",
        "setup_knowledge_default": "长期知识库未指定，已按默认关闭。",
        "setup_confirm_core": "首次使用 --yes 时未明确传入全部功能开关（--knowledge {knowledge} / --raw {raw}）。"
                              "如果还没问过用户，请在回复中按 SETUP.md 确认长期知识库和原文层的选择。",
        "setup_scope_choice": "接入范围 [1 仅当前目录（默认），2 仅指定项目，3 全局生效]：",
        "setup_scope_invalid": "请输入 1、2 或 3，直接回车为仅当前目录。",
        "setup_scope_local": "接入范围为仅当前目录。切到其他项目目录后，助手不会自动看到 ContextSeed。",
        "setup_scope_project": "接入指定项目时，请先核实并取得用户对项目规则文件路径的同意，再单独运行 --attach-entry。",
        "setup_scope_global": "全局接入时，请先核实并取得用户对客户端用户级规则文件路径的同意，再单独运行 --attach-entry。",
        "setup_scope_confirm": "首次安装还须确认接入范围（仅当前目录 / 仅指定项目 / 全局生效）。外部接入按 SETUP.md 单独执行。",
        "setup_external_entry": "- ContextSeed 本机库：{root}。\n"
                                "- 涉及跨对话任务、长期偏好或沿用上下文时，先读 {entry}。\n"
                                "- 通过 {task} 和 {context} 在该库读写。有其他 TM_ROOT 设置时请指定 {override}，勿把业务项目目录当作上下文库。",
        "setup_entry_attached": "已接入或核对受管指针：{path}",
        "setup_entry_removed": "已移除受管指针：{path}",
        "setup_entry_missing": "未发现受管标记块：{path}",
        "setup_language": "AI 回复与任务卡正文使用什么语言 [默认 {default}]：",
        "setup_actor": "本机默认署名 [默认 {default}]：",
        "setup_remote": "当前 origin 推送目标为 {remote}；输入私有仓库地址，填 local 切纯本机，或回车跳过：",
        "setup_first": "现在手头有哪件事想先记下来？（填标题建首卡并清示例，留空跳过）：",
        "setup_domain": "领域名（英文小写）[默认 {default}]：",
        "setup_next": "下一步是什么？[默认 {default}]：",
        "setup_baseline": "把已有任务卡记为基线，避免首次整理全部入队？[默认是]：",
        "setup_baseline_invalid": "请输入是或否，直接回车为是。",
        "kb_home": "首页",
        "kb_catalog": "目录",
        "kb_archive": "档案",
        "kb_changelog": "更新记录",
        "kb_pending": "待定",
        "kb_about": "关于我",
        "kb_communication": "沟通习惯",
        "kb_communication_summary": "记录长期适用的沟通习惯。",
        "kb_pending_text": "在这里记录需要核实的知识。",
        "kb_rules": "先读 [[目录]]，再查相关短页。长期知识按主题整理，任务进度留在任务卡。细节和出处放入 `档案/` 并从短页链接。原话保留出处，推测标明，未经确认的内容先记入 [[待定]]。不保存凭据或禁记内容。",
        "setup_entry": "- 本机个人知识库在 `{root}/`。查长期知识先读 `{root}/{index}.md`，维护按 `{root}/AGENTS.md`。",
        "kb_index_filename": "00-知识库索引.md",
        "kb_index_title": "知识库总索引",
        "scope_public_dir": "公共",
        "scope_dir_prefix": "范围-",
        "card_auto_heading": "## 机器核验定稿（自动同步区，请勿直接手改本区）",
        "card_human_heading": "## 个人补充与笔记（手写区，同步时原样保留）",
        "card_current_confirmed": "### 当前有效定稿",
        "card_history_trail": "### 历史演变与已撤销记录",
        "stale_header": "静默事项轻量复核（沉默不代表放弃，不会自动取消或归档）",
        "stale_more_hint": "另有 {count} 张静默卡待下一批核对（可调 --limit 查看）",
        "stale_empty": "当前没有超过静默阈值的活跃或等待任务。",
        "stale_choices": "请回复每项：继续 / 搁置 / 取消",
    },
    "en": {
        "setup_knowledge": """
Would you like AI to maintain a long-term knowledge base?
It keeps lasting preferences, decisions, and lessons available across conversations and assistants.

  1. Off (default). Keep task progress and decisions in task records.
  2. From task cards. Use task cards only. Other files require one-time consent.
  3. Tasks and approved sources. Also use sources you explicitly authorize for ongoing import.

Task recording works in all three modes. Nothing runs in the background.
Knowledge maintenance uses additional AI quota. You can change this later and existing notes are kept.
""",
        "setup_knowledge_choice": "Choose 1, 2 or 3 [default 1, off]: ",
        "setup_knowledge_invalid": "Enter 1, 2 or 3, or press Enter to leave it off.",
        "setup_raw": "Enable the local raw archive (raw/) for read-only context lookup by message anchor? "
                     "If your client has no built-in adapter, ask your AI to use the nine-field JSONL schema in "
                     "adapters/README.md to find a read-only export method.",
        "setup_raw_choice": "Raw archive [n/1 off, y/2 on, default {default}]: ",
        "setup_raw_invalid": "Enter n, 1, y or 2, or press Enter for the default.",
        "setup_noninteractive": "Setup cannot apply defaults in a non-interactive terminal. First ask the user "
                                "about the long-term knowledge base, raw archive, and entry scope (current directory only / "
                                "selected projects / global). Other options such as "
                                "collaboration, language, private Git sync, Obsidian graph, review cadence and "
                                "excluded terms can be customized. After the reply, run with --yes, --knowledge and --raw.",
        "setup_knowledge_default": "Long-term knowledge was unspecified and defaults to off.",
        "setup_confirm_core": "First setup with --yes omitted at least one core option "
                              "(--knowledge {knowledge} / --raw {raw}). If you have not asked the user yet, confirm "
                              "the long-term knowledge base and raw archive choices in your reply, following SETUP.md.",
        "setup_scope_choice": "Entry scope [1 current directory only (default), 2 selected projects, 3 global]: ",
        "setup_scope_invalid": "Enter 1, 2 or 3, or press Enter for current directory only.",
        "setup_scope_local": "The entry applies to this directory only. Assistants in other projects will not automatically see ContextSeed.",
        "setup_scope_project": "Verify the project rules file and get user approval for its path before running --attach-entry separately.",
        "setup_scope_global": "Verify the client's user-level rules file and get user approval for its path before running --attach-entry separately.",
        "setup_scope_confirm": "Confirm the entry scope on first setup (current directory only / selected projects / global). Follow SETUP.md for external files.",
        "setup_external_entry": "- Local ContextSeed library: {root}.\n"
                                "- For cross-chat tasks, lasting preferences, or context from earlier conversations, read {entry} first.\n"
                                "- Read and write the library with {task} and {context}. If TM_ROOT is already set, use {override}. Keep the business project separate from the library.",
        "setup_entry_attached": "Managed pointer installed or verified: {path}",
        "setup_entry_removed": "Managed pointer removed: {path}",
        "setup_entry_missing": "No managed marker block found: {path}",
        "setup_language": "Language for replies and task cards [default {default}]: ",
        "setup_actor": "Default local author [default {default}]: ",
        "setup_remote": "Current push target: {remote}. Enter a private remote, local, or press Enter to skip: ",
        "setup_first": "First task title (also removes built-in examples, or press Enter to skip): ",
        "setup_domain": "Lowercase domain [default {default}]: ",
        "setup_next": "Next step [default {default}]: ",
        "setup_baseline": "Baseline existing task cards so they do not fill the first review queue? [Y/n]: ",
        "setup_baseline_invalid": "Enter yes or no, or press Enter for yes.",
        "kb_home": "Home",
        "kb_catalog": "Index",
        "kb_archive": "Archive",
        "kb_changelog": "Changelog",
        "kb_pending": "Pending",
        "kb_about": "About",
        "kb_communication": "Communication",
        "kb_communication_summary": "Records lasting communication preferences.",
        "kb_pending_text": "Use this page for knowledge that needs verification.",
        "kb_rules": "Read [[Index]] before opening relevant notes. Organize lasting knowledge by topic and keep task progress in task cards. Link details and sources from the short note to `Archive/`. Attribute quotes, label inferences, and put unconfirmed material in [[Pending]]. Keep credentials and excluded material out.",
        "setup_entry": "- For local knowledge, start at `{root}/{index}.md` and follow `{root}/AGENTS.md` when editing.",
        "kb_index_filename": "00-Knowledge-Index.md",
        "kb_index_title": "Knowledge Base Index",
        "scope_public_dir": "public",
        "scope_dir_prefix": "scope-",
        "card_auto_heading": "## Verified Record (Auto-Synced Zone — Do Not Edit Inside Markers)",
        "card_human_heading": "## Personal Notes (Human-Owned Zone — Preserved Verbatim on Sync)",
        "card_current_confirmed": "### Active Confirmed Decisions",
        "card_history_trail": "### Revision & Withdrawal Trail",
        "stale_header": "Silent Task Intent Check-In (Silence is not abandonment; nothing is auto-closed)",
        "stale_more_hint": "{count} more silent cards deferred to next batch (adjust --limit to view)",
        "stale_empty": "No active or waiting tasks exceed the silence threshold.",
        "stale_choices": "Reply per item: continue / park / cancel",
    },
}

_ZH_MARKERS = ("中", "zh", "chinese")
_EN_MARKERS = ("en", "english")


def resolve_locale(lang: str | None) -> str:
    """归一化语言名：zh 变体返回 "zh"，en 变体与未知语言返回 "en"。"""
    raw = (lang or "").strip().lower()
    if any(marker in raw for marker in _ZH_MARKERS):
        return "zh"
    if any(marker in raw for marker in _EN_MARKERS):
        return "en"
    return "en"


def t(key: str, lang: str | None = None, **kwargs) -> str:
    """取双语词典条目并安全格式化。

    查 zh/en 词典，缺键先回退 en 再回退 key 本身；
    **kwargs 格式化失败（缺参数、花括号非法）时返回未格式化模板，绝不抛异常。
    """
    table = _STRINGS.get(resolve_locale(lang)) or _STRINGS["en"]
    tmpl = table.get(key)
    if tmpl is None:
        tmpl = _STRINGS["en"].get(key, key)
    if not kwargs:
        return tmpl
    try:
        return tmpl.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return tmpl


def layout_locale(root, lang=None):
    """Identify the existing short-page language, preferring a complete layout."""
    candidates = (resolve_locale(lang), "zh" if resolve_locale(lang) == "en" else "en")
    for keys in (("kb_home", "kb_catalog"), ("kb_home",), ("kb_catalog",)):
        for locale in candidates:
            if all((root / (t(key, locale) + ".md")).is_file() for key in keys):
                return locale
    return candidates[0]
