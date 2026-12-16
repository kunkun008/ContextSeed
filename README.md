# Agent 工作记忆库（v2）

[English Version](README.en.md)

一套纯 Markdown、零第三方依赖、可 Git 多端同步的轻量工作记忆体系。目标只有一个：**换任何 AI（Claude Code、Gemini CLI、Codex、OpenMausBot 或本地模型）接手你的工作，都能低成本读懂现状、不漏用户决定、不重踩旧坑。**

## 三层按需阅读模型（读够就停）

1. **第 1 层 · 索引层**：
   - `INDEX.md`（根目录）：恒定长度的全局驾驶舱与领域路由表（全局计数、未读留言提醒、等用户事项、各领域入口）。
   - `tasks/<domain>/INDEX.md`：单领域活跃任务索引，专岗 AI 平时只需读自己这一份。
   - `tasks/archive/INDEX.md`：独立归档总索引，平时不读（0 token），查历史时再翻。
2. **第 2 层 · 接手摘要层**：
   - `python3 tools/tm.py brief <卡号>`：自动置顶该卡的未消化蜂群留言，紧接「摘要 + 全部用户决定 + 全部注意事项 + 最近 10 条日志」。
   - `python3 tools/tm.py find <关键词>`：搜索头部、摘要、用户决定、注意事项与日志，仅列出命中的卡及一行命中位置。
3. **第 3 层 · 完整全文与产物层**：
   - `tasks/<domain>/<卡号>.md` 完整记录，以及 `artifacts/` 中的大文件、截图与导出产物。

## 目录结构（英文骨架 + 正文按用户语言）

```text
.
├── AGENTS.md                   # 给工作 AI 看的纯运行规则（自动镜像到 CLAUDE.md / GEMINI.md）
├── README.md / README.en.md    # 给人看的中英双语说明
├── INDEX.md                    # 第 1 层全局路由索引（脚本自动生成，勿手改）
├── tasks/
│   ├── <domain>/               # 按领域分目录（如 net/、life/、work/）
│   │   ├── INDEX.md            # 该领域专属索引（脚本自动生成）
│   │   ├── <id>.md             # 任务卡：<domain>-<YYYYMMDD>-<slug>.md
│   │   └── inbox/<id>/         # 蜂群暂存区：非负责人留言的独立小文件（零冲突）
│   └── archive/                # 归档区（按年份存放）
│       ├── INDEX.md            # 归档总索引（平时不读，查历史用）
│       └── <YYYY>/
├── roles/                      # 各岗位的长期说明（如 roles/netadmin.md）
├── templates/                  # 结构参考模板（role.md、task.md，长期保留）
├── artifacts/                  # 大体积交付物/截图/日志（已进 .gitignore）
└── tools/
    ├── setup.py                # 首次初始化（支持任意语言）、建首卡清示例、拼装独立角色入口
    └── tm.py                   # 7 条日常命令（new/brief/find/write/note/close/sync）+ 只读 check
```

## 快速上手

1. **初始化并确认同步目的地（避免把私人任务推向公开模板仓库）**：
   支持任意大模型会说的语言（如 `简体中文`、`English`、`日本語`、`Español` 等）。
   - **仅本机使用**（移除模板自带 `origin`）：
     ```bash
     python3 tools/setup.py --yes --detach-origin --lang "简体中文" --actor "我的助手" \
       --first-domain misc --first-slug first-task --first-title "梳理手头第一件事" --first-light
     ```
   - **多端 Git 同步**（替换为你的私有仓库地址）：
     ```bash
     python3 tools/setup.py --yes --remote <你的私有仓库URL> --lang "简体中文" --actor "我的助手" \
       --first-domain misc --first-slug first-task --first-title "梳理手头第一件事" --first-light
     ```
   交互式引导也可直接运行 `python3 tools/setup.py`。建完首卡会自动清理内置示例卡（你新建的任务卡、带新留言的示例卡与 `templates/` 均会保留）。首次运行 `tm.py sync` 推送前，请确认 `git remote -v` 指向你的私有仓库。

2. **为独立工作目录的 AI 拼装角色入口（可选）**：
   ```bash
   python3 tools/setup.py --role netadmin --out /path/to/netadmin-workspace --all-clients
   ```
   将公共 `AGENTS.md` 与 `roles/netadmin.md` 拼装写入目标目录，不会覆盖共享仓库根目录。若多个 Bot 在 OpenMausBot 里共用本仓库目录，把各自 `roles/<角色>.md` 正文放入对应 Bot 的 `SOUL.md` 即可。

3. **命令与环境说明**：
   - 运行 `python3 tools/tm.py -h` 或 `python3 tools/tm.py <子命令> -h` 查看参数与示例。默认使用 `python3`，若当前环境找不到 `python3`（如部分 Windows 环境）换用 `python` 或 `py`；多行内容推荐 `--file <utf8.txt>`。
   - **自动同步与只读接手**：配置远端后，写卡命令（`new`/`write`/`note`/`close`）提交后会自动推送，推不上去会保留本地提交并提示“已记在本机，还没同步”（冲突不强推）；`sync` 失败时仍可只读查看索引或运行 `brief`/`find`（注意内容可能不是最新），写入前仍需留意冲突。
   - **权限边界提示**：负责人限制只防误改，不防冒名。
   - **Codex `workspace-write` 沙箱注意**：Codex 的 `workspace-write` 模式默认将 `.git` 目录设为只读（且默认禁用网络），该模式下写卡会落盘并打印未提交文件清单及补救方法（同时登记到 `.tm-pending.json`，放开权限后再次写卡或运行 `tm.py sync` 会自动补交）。推荐做法：保持 `workspace-write`，写完卡后在沙箱外的终端执行 `python3 tools/tm.py sync` 补交并推送；仅单独放开 `.git` 写权限而不关闭沙箱的细粒度配置（因 Codex 版本而异）**待确认**。

## 可选外接能力（核心库零耦合）

- **知识库插件**：独立仓库（如 Obsidian），卡片头部 `kb:` 指向目标页，`settle: pending` 标记待沉淀。
- **看板插件**：只读解析 `INDEX.md` 与 `tasks/*/*.md`。
- **语义搜索插件**：卡头已预留稳定 `id`、`domain`、`tags` 与固定二级标题，本地索引目录 `.tm-index/` 及 `*.db` 已加入 `.gitignore`，未来外挂向量/语义检索无需改卡片格式。
- **原文归档插件**：对话导出工具可独立归档原始聊天记录，需要溯源时按「用户决定」里的原话与日期反查，不在核心任务库维护双向指针。
