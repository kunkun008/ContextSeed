# 编程客户端的对话怎么进原文层

> 2026-12-28 在 Linux 上实测。客户端升级后记录格式可能变，读不出或条数明显不对时先停下核对。

整理知识库时自动导出，不常驻后台。只读客户端自己的记录，不改它。

## 1. 先和本人定三件事

1. **哪个软件、哪些目录里的对话**。按项目目录选，不限目录写 `all`。
2. **从哪天开始**。不写就从现在起。
3. **哪些对话不要**。单个对话用 `--raw-exclude <对话编号>` 排除。

同意后登记一次，每个软件各一次：

```bash
python3 tools/setup.py --yes --knowledge extended --raw on \
  --raw-auto claude --raw-include <项目目录或 all> --raw-since 2026-12-28
python3 adapters/export_clients.py --app claude --configured --dry-run   # 只看条数
python3 tools/context.py collect                                          # 以后每次整理
```

`--raw-auto` 可写 `claude`、`codex`、`agy`、`opencode`、`mira`、`alma`。数据目录不在默认位置时加 `--raw-home <目录>`。

## 2. 各软件从哪里读，什么算本人的话

只有本人在这个软件里打的字算 `user`，才会列入待整理。脚本调用、别的软件代为启动的引擎、定时任务、派生的子对话不算。一个对话里没有任何本人打的字，整段不存。

| 软件（实测版本） | 读哪里 | 算本人打字的依据 |
|---|---|---|
| Claude Code 2.1.358 | `~/.claude/projects/*/*.jsonl`（随 `CLAUDE_CONFIG_DIR`） | 终端、VS Code、桌面版里打的或排队发出的消息 |
| Codex 0.179.0 | `~/.codex/sessions/`、`archived_sessions/`（随 `CODEX_HOME`） | 终端、编辑器扩展、桌面版开的对话，子代理除外 |
| Antigravity CLI 1.6.4 | `~/.gemini/antigravity-cli/` 的 `history.jsonl` 和 `brain/` | 输入历史里有同一句 |
| OpenCode 2.3.2 | `~/.local/share/opencode/opencode.db`（随 `XDG_DATA_HOME`） | 消息带界面才有的 `agents` 字段 |
| Mira 0.0.928 | `~/.mirasim/sessions/`（随 `MIRASIM_HOME`） | 不是脚本或别的代理开的对话，也不是定时运行 |
| Alma Server 0.4.3066 | 数据目录里的 `chat_threads.db`（随 `ALMA_DATA_DIR`） | 消息来源是界面或定时发送 |

Alma 默认数据目录：Linux `~/.local/share/alma`，macOS `~/Library/Application Support/alma`，Windows `%APPDATA%\alma`。用 `--data-dir` 启动的要加 `--raw-home`。

实测到什么程度：

- Claude Code、Codex、Antigravity、OpenCode 在各自的终端界面里实打过，导出与打的字一致。编辑器扩展和桌面版按程序里的标记处理，没有实测。
- Mira 和 Alma 是按界面所用的本机接口发的，没有点网页界面。Mira 的定时运行只按它的记录格式做了样例测试。

## 3. 分不清的情况

- **Alma**：脚本直接调本机接口发的消息和界面发的一样，会算成本人。Telegram、Discord、微信等渠道来的消息可能是别人发的，只存作上下文，前面写［聊天渠道］。无痕对话、定时任务对话、子对话不读。
- **Mira**：脚本开的对话如果本人后来接着打字，脚本的第一句也会算成本人。自动续跑的轮次分不出来。
- **Antigravity、OpenCode**：依据的是没有公开文档的本机记录，换版本后先用 `--dry-run` 核对。
- **Claude Code** 默认只保留 30 天记录（设置项 `cleanupPeriodDays`），整理间隔不要超过它。

## 4. 只想手动导一个对话

| 软件 | 官方办法 | 出处 |
|---|---|---|
| Claude Code | `/export`，纯文本 | <https://code.claude.com/docs/en/sessions> |
| Codex | `/export`，Markdown | <https://learn.chatgpt.com/docs/developer-commands?surface=cli> |
| Antigravity CLI | 没有导出命令，只能 `/copy` | <https://antigravity.google/docs> |
| OpenCode | `opencode session export <编号>` | <https://opencode.ai/docs> |
| Mira | 对话里的分享与导出 | <https://mira.pro/docs/sessions> |
| Alma | 对话菜单导出 JSON / Markdown / PDF；设置 → 数据 → 导出全部 | <https://alma.now/docs/guide/threads> |

这些导出文件不会自动进原文层。要收的话按 [适配器说明](../../adapters/README.md) 的格式转成月文件，再 `collect --feed`。网页版 ChatGPT、Claude、Gemini 只能先在官网申请导出，同样要转换，本库不会自己去下载。

OpenMausBot 见 [openmausbot.md](openmausbot.md)。
