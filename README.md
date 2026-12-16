# agent-work · 换一个 AI，继续手头的工作
在 GitHub 分支选择器中切换到 `v1`，可查看旧版的完整示例工作区。


[English](README.en.md) · [快速上手](#快速上手) · [验收方法](TESTING.md) · [版本演进](CHANGELOG.md)

**开发预览 · 使用合成示例。请在独立副本试用，先断开模板远端，个人工作记录只进自己的私有库。**

今天用一个助手写代码，明天换另一个助手，只说一句「接着做」。我希望它能找到手头的任务，知道上次验证到了哪一步、哪些办法试过、我后来改了什么决定，还能指出依据。即使原来的聊天软件不再可用，这些信息也应该留在自己手里。

最容易丢失的往往是一句很短的话。比如我先说「周五发布」，后来补了一句「暂停，等复核」。接手人应该先看到暂停的要求，同时还能查到原计划和变更原因。这个例子也说明了为什么要把历史和当前行动分开。

## 三分钟试读

准备 Python 3.11 和 Git。在解压后的项目根目录执行下面两条只读命令，Windows 可用 python 代替 python3。

    python3 tools/tm.py brief demo-20261210-backup-audit
    python3 tools/tm.py brief demo-20261210-backup-audit --full

第一条展示接手需要的内容，包括一条刻意保留的未处理留言。第二条还原决定和日志。新助手要先核对留言，再判断能否继续。可以用 [验收清单](TESTING.md) 检验自己的模型。

## 设计边界

- **用户掌握记录。** Markdown 可直接阅读，Python 标准库负责校验，Git 用于可选同步。无需购买特定模型服务。
- **按需阅读。** 从索引找到卡号，先读简报，有争议再查历史。AI 判断语义，脚本核对版本、负责人和引用。
- **减少重复维护。** 下一步只存入卡头。多人可以追加留言，负责人核对后逐条确认。姓名字段用于协作约定，不能替代访问控制。
- **保持可拆分。** 任务库单独可用。知识库回答长期事实，任务卡保存当前行动和证据。插件不应成为开始工作的前提。

## 补丁版写入约定

先用 brief 取得 version。替换摘要、关闭、交接和替代旧决定时带上 --expect-version。版本不符就重新阅读并合并，不可只刷新版本重试。下面的 ID、操作者和版本需换成自己私有副本中的值。

    python3 tools/tm.py write ID decisions --as Alice --kind 原话 --source meeting-01 "周五发布"
    python3 tools/tm.py brief ID
    python3 tools/tm.py write ID decisions --as Alice --kind 原话 --source meeting-02 --replaces 1 --expect-version VERSION "暂停，等复核"
    python3 tools/tm.py brief ID
    python3 tools/tm.py write ID summary --as Alice --expect-version VERSION --next "等待复核" "目标为发布，现已暂停"

替代编号来自当前卡。替代会保留旧决定和先前摘要，把下一步改为核对提醒。若用户只说「第二个」，来源需包含必要的选项上下文。缺原文用 --kind 转述，推测只记日志。历史卡仍需人工核对，工具无法猜出哪段自然语言已被撤回。

## 直接续做和交接

同一岗位换模型时，按原负责人读取简报并续做。无需先叫原助手交出。换负责人时，使用当前版本和自己的身份认领待接手卡，省略状态参数，系统会恢复交出前的状态。旧卡缺少历史状态时默认恢复进行中，先人工核对是否仍在等反馈。

    python3 tools/tm.py close ID --as Bob --owner Bob --expect-version VERSION

确实由用户指定改派时，原卡无需预先进入待接手。上例增加 --force 和 --summary 记录授权来源，随后重新读取。--force 是已有的人工覆盖选项，不是权限认证。仅仅看到任务不构成改派依据。

替代决定时，已核对限制可同时传 --summary 和 --next 原子更新。省略两者则暂停，核对后再写摘要。旧卡出现替代标记或撤回类关键词会提示核查，原文在 brief --full。关键词无法覆盖所有语义。

已排除方案记入注意事项，写清条件和版本。归档简报优先展示 close --summary 的结论，历史摘要和失败记录仅供追溯。

## 三层按需阅读模型（读够就停）

1. **第 1 层 · 索引层**：
   - `INDEX.md`（根目录）：恒定长度的全局驾驶舱与领域路由表（全局计数、未读留言提醒、等用户事项、各领域入口）。
   - `tasks/<domain>/INDEX.md`：单领域活跃任务索引，专岗 AI 平时只需读自己这一份。
   - `tasks/ARCHIVE.md`：独立归档总索引，平时不读（0 token），查历史时再翻。
2. **第 2 层 · 接手摘要层**：
   - `python3 tools/tm.py brief <卡号>`：自动置顶该卡的未消化蜂群留言，紧接「摘要 + 当前决定 + 注意事项 + 日志行数」。
   - `python3 tools/tm.py find <关键词>`：搜索头部、摘要、用户决定、注意事项与日志，仅列出命中的卡及一行命中位置。
3. **第 3 层 · 完整全文与产物层**：
   - `tasks/<domain>/active/<卡号>.md` 完整记录，以及 `artifacts/` 中的大文件、截图与导出产物。

## 目录结构（英文骨架 + 正文按用户语言）

```text
.
├── AGENTS.md                   # 给工作 AI 看的纯运行规则（自动镜像到 CLAUDE.md / GEMINI.md）
├── README.md / README.en.md    # 给人看的中英双语说明
├── INDEX.md                    # 第 1 层全局路由索引（脚本自动生成，勿手改）
├── agents/
│   ├── AGENT.template.md
│   └── <role>/AGENT.md
├── tasks/
│   ├── ARCHIVE.md
│   └── <domain>/
│       ├── INDEX.md
│       ├── active/<id>.md
│       ├── archive/<YYYY>/<id>.md
│       └── inbox/<id>/
├── templates/task.md
├── artifacts/README.md         # 本地产物存放说明
├── tests/                      # 仅源码版，含隔离测试样本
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
   只写入指向工作库和岗位文件的短入口。旧入口有其他内容时拒绝覆盖。共享目录的助手可在自身配置中指向 `agents/<岗位短名>/AGENT.md`。

3. **命令与环境说明**：
   - 运行 `python3 tools/tm.py -h` 或 `python3 tools/tm.py <子命令> -h` 查看参数与示例。默认使用 `python3`，若当前环境找不到 `python3`（如部分 Windows 环境）换用 `python` 或 `py`；多行内容推荐 `--file <utf8.txt>`。
   - **自动同步与只读接手**：配置远端后，写卡命令（`new`/`write`/`note`/`close`）提交后会自动推送，推不上去会保留本地提交并提示“已记在本机，还没同步”（冲突不强推）；`sync` 失败时仍可只读查看索引或运行 `brief`/`find`（注意内容可能不是最新），写入前仍需留意冲突。
   - **权限边界提示**：负责人限制只防误改，不防冒名。
   - **Codex `workspace-write` 沙箱注意**：Codex 的 `workspace-write` 模式默认将 `.git` 目录设为只读（且默认禁用网络），该模式下写卡会落盘并打印未提交文件清单及补救方法（同时登记到 `.tm-pending.json`，放开权限后再次写卡或运行 `tm.py sync` 会自动补交）。推荐做法：保持 `workspace-write`，写完卡后在沙箱外的终端执行 `python3 tools/tm.py sync` 补交并推送；仅单独放开 `.git` 写权限而不关闭沙箱的细粒度配置（因 Codex 版本而异）**待确认**。

## 扩展路线

**已提供知识页校验。** 卡头 kb 填稳定 ID，知识页以三条短横线包围的文件头写一行 id: device-nas。ID 采用英文字母、数字、点、下划线或短横线。运行 python3 tools/tm.py check --kb-root ../my-kb 检查重复和缺失引用。页面改名后相同 ID 仍可找到。旧文件路径需要核对后迁移，正文中的任意链接不在校验范围内。

**规划中。** 以下设想与核心分开演进，尚未随本版提供。

- 原文归档适配器按平台导出、脱敏和备份。任务卡只留必要原话和可选来源号，原文不能取到时标注缺口。
- 独立整理助手读取允许访问的记录，提出长期事实和矛盾清单，经审核再更新知识库。
- Obsidian 可辅助检查库内链接。看板从索引和卡片生成，只读展示。语义检索作为可选工具。

为避免误推模板，程序拦截 GitHub 上同名 agent-work 远端的日常写入。请把自己的私有数据仓库命名为其他名称，例如 my-agent-notes。该保护无法判断任意远端的可见性，请自行核对。不要直接将个人工作副本发布。

按领域保存任务，交接只改变负责人。旧版卡片仍可原位查找，新归档写入所属领域。[产物目录](artifacts/README.md)默认只同步说明，实际文件需单独备份。自动化测试请使用源码仓库。
