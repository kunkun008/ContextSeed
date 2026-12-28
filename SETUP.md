# 第一次使用

## 首次安装前先问用户（硬规则）

**用户说「帮我安装」，指的是装好并且接上他正在用的这个 AI。** 只装了库、没接入，不算装完。顺序是：问清 → 装库 → 接入 → 核对 → 报告。

先运行 `python3 tools/setup.py --show`。若返回 `configured: false`，且用户只说「帮我安装」「帮我初始化」或尚未明确四项核心选择，助手必须停下来，在同一条对话消息里确认长期知识库、原文层和接入范围，以及文档和成品放哪里，等用户回复后再运行 `setup.py --yes`。已经明确的选择可以简短复述，只追问还缺的。首轮禁止直接套用 `solo + off` 初始化或清理示例。

**问题直接写在回复正文里，然后结束这一轮，等用户回话。** 不要用弹窗、选项卡片或倒计时提问工具（例如 Codex 的 `request_user_input`），它们可能超时自动跳过。空回答、超时和跳过提示都不算用户回答过，这时把问题用文字重发一次并停下。缺 Python 等前提时，也在同一条消息里说明并征求同意，不要只报错。

首轮没有提到某项，必须先问。问过并收到回复后，用户明确跳过、略过某一项或说「你帮我配好」，按下面的默认值办，并在报告里说明：知识库和原文层 `off`，文件集中放，接入范围是**发起安装时用户打开的那个目录**（`--entry-scope project --project <该目录>`）。那个目录就是本库时用 `local`。全局接入会影响所有项目，只在用户明确选择时用。

1. **长期知识库**：关闭、从任务整理、任务加指定资料。按下文说明关闭后仍能记任务，查长期偏好或经验要翻任务记录。以后可随时改。
2. **原文层**：关闭或开启。开启后可用任务卡上的消息锚点只读回查原文前后文。Claude Code、Codex、Antigravity CLI、OpenCode、Mira、Alma 和 OpenMausBot 的对话有内置导出，在整理时自动存进来。开启本身只准备本地目录和游标，导出哪些目录、从哪天开始另行确认。
3. **接入范围**（`--entry-scope local|project|global`）：仅当前目录 / 仅指定项目 / 全局生效。这里的“当前目录”指本库目录，用户现在打开的那个目录属于“指定项目”。若不写入全局或指定项目的规则文件，ContextSeed 只在自身目录的对话中生效。切到其他业务项目文件夹后，助手看不到这套系统。提问时一并告诉用户：回答后会直接接入，接入会写客户端的规则文件、放行本库的任务命令、登记开对话速览（视客户端而定），改前备份，可撤回。用户的回答就是同意，不再另问一次。
4. **文档和成品放哪里**（`--files together|free`）：集中放在本库，或留在各自的地方。问法见下文「文档和成品怎么问」。

提问末尾附上可选入口：「协作方式（单人/多对话/固定岗位）、语言、私有 Git 同步、Obsidian 图谱、整理频率和禁记词会先按常用方式处理；如果你喜欢自定义，现在可以挑想改的项一并告诉我，之后也能随时调整。」

## 装库一次，接入每个助手一次

- **装库**只做一次：问清四项选择，运行 `setup.py --yes`，得到任务卡、知识库和全局默认值。
- **接入**每个助手各做一次：Claude Code、Codex、Antigravity CLI、OpenCode 运行 `--connect`（见「一条命令接入」），其他运行 `--attach-entry`，都不再运行 `--yes`。库还没装好时接入会被拒绝。
- 第二个及以后的助手发现 `--show` 已是 `configured: true` 时，直接走接入，不改全局署名和协作方式。确实要改全局默认才加 `--change-defaults`。

## 安装步骤

请让有权读写此目录的助手代办。可以直接说「我用几个对话写剧本，帮我在本机接着记，别读聊天记录」。不需要用户取岗位名、选内部字段、安装 Git 或提供模型账号。

0. 记下用户发起安装时打开的目录，接入时要用。下载、解压或进入库目录之后，这个目录不会变。
1. 核对工作目录，读 `python3 tools/setup.py --show` 和 `python3 tools/tm.py --version`。`configured: false` 表示本机未初始化。`ask_before_setup` 列出还没确认的核心选择，装库后仍会保留，直到明确传入对应选项。已有设置优先沿用，旧工作库单独处理。不要覆盖现有入口或把一个旧库当空白模板。检查 `TM_ROOT`、`TM_ACTOR` 是否指向预期目录和身份。
2. 从说话习惯和工作安排推断。一个固定助手用 `solo`。开多个对话共同续做用 `shared`，建卡省略 `--owner`，共享卡归 `@shared`，操作保留实际署名。有固定分工用 `roles`，每个助手用自己的 `--as` 或环境变量 `TM_ACTOR`，漏写会被拒绝，建卡指明 `--owner`。混合场景可在 shared 下为少数卡指定负责人。切换模式不会批量改旧卡。
3. 默认仅本机、用用户常用语言。首次安装明确传入 `--knowledge`、`--raw`、`--entry-scope` 和 `--files`，已有设置优先沿用。仅授权从任务卡整理时用 `cards`，明确允许持续导入指定摘录时用 `extended`。仅授权单次文件时保持 `cards`，用 `python3 tools/context.py collect --feed 文件 --once 授权出处`。敏感内容不保存。同目录知识默认在 `knowledge/`，外部位置用 `--kb-root`，切换只改指向。
4. 推荐用独立解压目录。若克隆了模板，先用 `--detach-origin` 断开模板，勿在有真实远端的旧库执行。只在核实目标为用户自己的私有仓库后使用 `--remote`。启用 Git 时写卡可能自动推送，GitHub 上名为 `agent-work` 或 `ContextSeed` 的推送目标都会被拦截，私人仓库使用其他名称。地址拦截不能鉴别所有公开仓库。不要在地址、任务或命令中放凭据。
5. 按已确认的知识库和原文层选择配置，并用 `--show` 读回。**给用户自己用的新库一律带 `--clean-demo`**，不带的话内置示例卡会留在库里，`tm.py start` 把它们列成进行中和等回复的事。以下命令假定原文层选择关闭。首张真实卡先查重。空白模板转自用时 `--clean-demo` 只清除内置且未改的示例，已修改或有新留言的保留。由这些示例产生的待整理候选会一并清掉。传 `--first-title` 建首卡也会清未改示例。演示和接手已有工作无需清理。用 `python3 tools/tm.py check --strict` 复核，原始示例刻意有未读提醒。装库命令只记录接入范围，**不会接入**，接着做第 6 步。

    python3 tools/setup.py --yes --mode solo --actor 助手 --lang 简体中文 --knowledge off --raw off --entry-scope local --files together --clean-demo
    python3 tools/setup.py --yes --mode shared --actor 编剧对话 --knowledge cards --raw off --entry-scope project --files together --clean-demo
    python3 tools/setup.py --yes --mode roles --actor 协作示例 --knowledge off --raw off --entry-scope global --files free --clean-demo

6. 接入并核对。范围是 `local` 时库目录里开对话即可用，告诉用户别的目录看不到。其他范围运行：

    python3 tools/setup.py --connect auto --entry-scope project --project <发起安装时打开的目录>
    python3 tools/setup.py --verify

   全局接入把前一行换成 `--connect auto --entry-scope global`。`--connect` 不支持的客户端按「接入范围与外部规则文件」用 `--attach-entry`。`--show` 里的 `connected` 列出已经接上的客户端。
7. 向用户报告：库在哪，接上了哪个 AI、在哪个目录生效，原文层开没开，改过哪些文件。提醒开一个新对话才生效。任何一步没做成就直说没装完、卡在哪，不要说「已经配好」。

本机 Git 还没有提交身份时，安装照常完成，文件先存在本机并提示一次。设好 `user.name` 和 `user.email` 后运行 `python3 tools/tm.py sync` 会自动补交。

配置会同步更新三个入口的语言约定。开局消息同时提到的任务也要接着处理。先查旧卡，按实际需要记下有待跟进、要保留的事，再用 `brief` 核对。只要求试用或查看时不要记入个人资料。

## 一条命令接入

```bash
python3 tools/setup.py --connect auto --dry-run        # 先看会改什么，不写文件
python3 tools/setup.py --connect auto                  # 当前对话所在的客户端
python3 tools/setup.py --connect codex --connect agy   # 写明客户端，可重复
python3 tools/setup.py --connect claude --entry-scope project --project <项目目录>
```

按已定的接入范围做三件事，不用用户手改配置：

1. 把接入块写进该客户端实际读取的规则文件。
2. 放行本库：Claude Code 和 Antigravity 只放行读本库、运行 `tools/tm.py` 和 `tools/context.py`、在本库 `docs/` 和 `bots/` 里写文件。Codex 只能按目录放行，整个本库目录可写。都不放开其他命令，不改审批模式和沙盒级别。
3. Claude Code、Codex 登记开对话自动送入速览。不要就加 `--no-hook`。

改过的文件先在原处留一份 `*.contextseed-bak-时间` 备份，输出里逐项列出改了什么。运行前把这些告诉用户并取得同意（首次安装时，提问里已经说明并得到回答就算同意），运行后把清单转给用户。撤回用 `--disconnect <客户端>`，只去掉这条命令加过的内容。

| 客户端 | 自动做到 | 还要用户做的 |
|---|---|---|
| Claude Code | 规则文件、放行、速览 | 无。助手替自己放行时客户端可能拦下，那就由用户在终端运行这条命令 |
| Codex | 规则文件、可写目录、速览（仅全局） | 速览要在 `/hooks` 里信任一次 |
| Antigravity CLI | 规则文件、放行 | 无 |
| OpenCode | 规则文件 | 无，默认权限就能用 |

Mira、Alma 用的是上面这些引擎：准备用哪个引擎，就在该引擎的对话里运行一次 `--connect <claude|codex|agy>`，这样改到的才是它实际读的目录。

只读沙盒、权限档案、不是纯 JSON 的设置文件等改不准的情况会原样不动，并打印要手动加的内容。

## 接入范围与外部规则文件

- **仅当前目录**：在 `ContextSeed/` 根目录开对话，沿用库自带的入口。
- **仅指定项目**：由助手实查指定项目中当前客户端实际读取的规则文件。在多人或公开 Git 仓库中，不要把包含本机绝对路径的指针提交到共享分支。优先选客户端可读取的本机专用规则文件，或将未跟踪的规则文件加入 `.git/info/exclude`。已跟踪的文件不受忽略规则影响。
- **全局生效**：由助手实查当前客户端的用户级全局规则文件。以下仅供参考，以本机客户端实查为准：

| 客户端 | 常见位置 | 容易接错的地方 |
|---|---|---|
| Claude Code | `~/.claude/CLAUDE.md` | 设了 `CLAUDE_CONFIG_DIR` 时改读那个目录里的 `CLAUDE.md` |
| Codex | `~/.codex/AGENTS.md` | 设了 `CODEX_HOME` 时改读那个目录；同目录有非空的 `AGENTS.override.md` 时只读它 |
| Antigravity / Gemini | `~/.gemini/GEMINI.md` 或 `~/.gemini/config/GEMINI.md` | 选一个即可 |
| OpenCode | `~/.config/opencode/AGENTS.md` | 设了 `XDG_CONFIG_HOME` 时在那个目录的 `opencode/` 下 |

Alma、Mira 这类代为启动上面引擎的客户端，可能给引擎换了 `HOME` 或 `CODEX_HOME`，同一个客户端里不同引擎读的文件也不一样。要在准备使用的那个引擎的对话里查这几个变量，每个引擎接一次。多个程序用同一账号时，这些文件可能是共用的，接入前告诉用户会一起生效。

选择外部接入后，助手先向用户报出目标规则文件的完整路径并取得同意，再从 ContextSeed 根目录运行 `python3 tools/setup.py --attach-entry <目标文件路径>`。重复传入该选项可接入多个已确认文件。加 `--actor <署名>` 和 `--role <岗位短名>` 可写入该助手自己的署名和岗位手册，不影响全局默认，再次运行会沿用。只追加或原地更新受管短指针块，保留用户原有规则。目标文件可以新建，父目录须已存在，目标及其上级路径不能有符号链接。卸载用 `python3 tools/setup.py --remove-entry <目标文件路径>`，只移除受管块及其添加的分隔换行。

指针块不复制整份 `AGENTS.md`，也不只留一个路径。它把必须先查的场景、查询顺序和安全底线直接写进去，其余规则仍以 `AGENTS.md` 为准。只写路径时，助手常常不去读。

有些客户端没有规则文件，只有设置框（例如 OpenMausBot 的 SOUL）。运行 `python3 tools/setup.py --print-entry --actor <署名> --role <岗位短名>`，把打印的内容贴进去。这种方式不登记路径，库搬家或升级后要重新粘贴，见「升级以后」。下面的手动做法用于 `--connect` 不支持或改不准的客户端。

**开对话自动送入（推荐）。** Claude Code、Codex 和 Gemini CLI 可以再登记一次 `python3 tools/setup.py --attach-hook <客户端设置文件的完整路径>`，之后每开一个新对话，速览、当前进展和知识库目录会直接送到助手面前，不靠它自觉去读。设置文件依次是 `settings.json`、`hooks.json`、`settings.json`：用户目录下的管所有项目，项目目录下的只管那个项目，同样先报路径、取得同意。Codex 登记后要在 `/hooks` 里信任一次。取消用 `--remove-hook`。Claude Code 已实测，另外两个按官方文档写，请开新对话核对。OpenCode 没有这种钩子，可以把 `knowledge/全局速览.md` 和 `tasks/CURRENT.md` 的完整路径加进它配置的 `instructions`。

接入后运行 `python3 tools/setup.py --verify`。它只读检查三个入口是否一致、全局速览是否可读、每个已登记助手的指针和自动送入是否还在且最新。它不能证明客户端真的加载了规则，仍要开新对话实测。

### 客户端权限

`--connect` 会自动做好。PATH 上没有 Python 3.11+ 时（例如 Windows 上只有旧版本，另装了一份给本库用），用那份新版本运行 `setup.py`，接入块、放行和速览里会写它的完整路径。路径带空格时，PowerShell 里要在前面加 `&`。

手动配置时：带目录沙盒或逐条批准的客户端，跨项目读写外部 `ContextSeed/` 会被拦，需要用户放行，或把 `ContextSeed/` 加入客户端允许目录。助手先说明要改哪个设置文件，同意后再改，或由用户自己改。`<库>` 换成完整路径。

- **Claude Code**（默认权限模式下不放行就记不了卡）：在 `~/.claude/settings.json` 里合并下面两项，保留原有内容。

```json
{"permissions": {"additionalDirectories": ["<库>"], "allow": ["Bash(python3 \"<库>/tools/tm.py\" *)"]}}
```

- **Codex**（默认的 `workspace-write` 沙盒下，别的项目里写卡会失败）：在 `config.toml` 里加入。

```toml
[sandbox_workspace_write]
writable_roots = ["<库>"]
```

- 其他客户端按它弹出的提示批准。

接入后在预期作用范围内开新对话，验证助手能按指针读取入口、查到测试卡。

## 更新到新版

用户把这句话发给 AI 就行，换上自己的路径：

> 读新版文件夹里 SETUP.md 的「更新到新版」，把我在 <现在的 ContextSeed 路径> 的库更新到这一版。先告诉我会换哪些文件、我自己改过哪些，等我同意再动手。

下面是给 AI 的步骤。不要把新版整个盖到旧库上，也不要在新文件夹里重新安装再搬记录。

**1. 准备三个文件夹**

- 现在的库：下面叫「库」。看 `VERSION` 记下现在的版本。
- 新版：从 [Releases](https://github.com/kunkun008/ContextSeed/releases) 下载，解压到库外面。
- 旧版原件：下载和库同一版本的压缩包，也解压到库外面，用来看出哪些文件是用户自己改过的。找不到这一版就跳过，改为逐个比较库和新版。

**2. 备份**

请用户先停下其他正在写这个库的 AI 和定时任务，用了私有 Git 的先 `sync`。再把整个库复制到库外面，连同隐藏文件（`.git`、`.tm-local.json`）。`bots/` 太大可以不复制，更新不会动里面的成品。

**3. 列出要换的文件，给用户看**

运行 `git diff --no-index --name-status <旧版原件> <库>`，标 `M` 的程序文件就是用户改过的。按下表分好，说清楚换哪些、合并哪些，等用户同意。

| 怎么处理 | 文件 |
|---|---|
| **直接换成新版** | `tools/`、`adapters/`、`templates/`、`tests/`、`README.md`、`README.en.md`、`SETUP.md`、`GUIDE.md`、`CHANGELOG.md`、`TESTING.md`、`VERSION`、`LICENSE`、`.gitattributes`、`docs/` 第一层的 `.md` 和 `docs/images/`、`raw/README.md`、`raw/guides/`、`bots/README.md`、`agents/AGENT.template.md` |
| **改过就合并，没改过直接换** | `AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`.gitignore`、`agents/kb/AGENT.md` |
| **不要动** | `tasks/`、`knowledge/`、`raw/` 里的其他内容、`docs/<卡号>/`、`bots/` 里的成品、`artifacts/`、用户自己的 `agents/<短名>/`、`INDEX.md`、`.tm-local.json` |

新版带的示例（`tasks/`、`docs/demo-*`、`bots/demo/`、`agents/daily/`、`agents/netadmin/`）不要复制进去。“直接换”的文件如果用户改过，先说明改了什么、换了会丢什么，由用户决定。

**4. 换文件**

- 文件夹是把新版的文件逐个盖过去，不要先删整个文件夹，里面可能有用户自己加的文件。
- 三份入口文件这样合并：以新版 `AGENTS.md` 为底，把用户自己加的规矩补回去，和新规则冲突的问用户。然后把它原样复制成 `CLAUDE.md` 和 `GEMINI.md`，三份必须一样。之前用短 `GEMINI.md` 的，保留原来那份。
- `.gitignore` 和 `agents/kb/AGENT.md` 同样以新版为底，补回用户加的内容。

**5. 在库里运行并核对**

    python3 tools/setup.py --show
    python3 tools/setup.py --yes --lang "<原来的语言>"
    python3 tools/tm.py check
    python3 tools/tm.py start

`--show` 里的 `ask_before_setup` 是还没问过用户的选择，新版可能多出来几项，例如文档和成品放哪里。问清楚后再加上对应的选项，例如 `--files together`。`--lang` 会把入口文件的语言改回原来的。再用 `find` 找一张用户熟悉的卡，确认记录都在。

开了知识库的，上面第二条会顺带装上或更新 Obsidian 图谱插件。运行前请用户关掉 Obsidian。不想要就加 `--no-obsidian`。

从 2.2 或更早更新，还有两处要补：

- 旧版不记得接入过哪些规则文件，`--verify` 会显示还没有登记。问用户在哪些项目或客户端接入过，逐个重新运行 `--attach-entry`。
- 开了知识库却提示没有全局速览页，就在知识库目录新建 `全局速览.md`（非中文库为 `Overview.md`），开头照其他知识页写 `summary`、`aliases`、`status`、`updated`，正文只放用户确认过的偏好和红线。

**6. 更新接入块**

照下面「升级以后」做。这一步最容易漏，漏了 AI 会继续按旧规则做事。

**7. 用了私有 Git 或多台设备**

`sync` 不会提交程序文件。先用 `git status` 核对，再 `git add` 刚换的文件并提交，然后 `sync`。其他设备 `sync` 后就有新程序，但每台设备的选择和接入块是分开的，第 5、6 步要在每台设备各做一遍。所有设备都更新完再继续写卡，避免新旧版本混用。

**出问题时**，从备份把换过的程序文件和 `.tm-local.json` 放回去，再重新登记接入块。不要用整个备份盖回去，更新后新写的任务卡会丢。确认正常用了几天，再问用户要不要删备份。

### 升级以后

只更新文件夹，不会改到贴在别处的接入块。每次升级都做这三步，不要凭“看起来没变”就告诉用户不用改：

1. 运行 `python3 tools/setup.py --verify`。登记过的规则文件和自动送入，过期的会列出来，用原路径重新运行 `--attach-entry` 或 `--attach-hook`。
2. 贴在设置框里的（例如 OpenMausBot 的 SOUL），`--verify` 查不到，要自己比对。接入块最后一行有「接入规则版本」，和 `--verify`、`tm.py start` 显示的不同，或者根本没写版本，就是旧的。用 `python3 tools/setup.py --print-entry --actor <署名> --role <岗位短名>` 重新打印，从 `contextseed:entry:start` 到 `contextseed:entry:end` 整段替换旧的，设置框里的其他内容不动，每个助手各换一次。更早的版本没有这两行标记，就找出讲 ContextSeed 或任务卡查法的那几段换掉。换完开一个新对话才会生效。助手自己不能改设置时，把打印的内容交给用户去贴。
3. 顺便看设置里有没有和新规则打架的旧话，例如“普通问答不读盘”“先查知识库再查任务卡”，有就请用户删掉。

`--show` 里 `files` 是空的，说明这个库还没选过文档和成品放哪里。找机会问用户，没选之前一切照旧。选了或改了这一项，接入块也会变，同样要更新。

## 文档和成品怎么问

用用户的语言照下面的意思问。两种选择的好处，还有不会移动已有文件、以后能改，都要讲到。

> AI 写的文档和做出来的成品（报告、网页、图片、视频），要不要集中放在 ContextSeed 目录里？
>
> 1. **集中放（推荐，默认）**：文档放 docs/卡号/，成品放 bots/<助手>/，都登记在对应的任务卡上。换个 AI 也知道去哪找，整理、备份和归档都方便。
> 2. **不集中**：文件留在各自的项目里，或你平时放的地方，任务卡只记位置。适合每个项目有自己的代码仓库、要和别人协作的情况。
>
> 选哪种都不会移动已有的文件，代码仓库也始终留在原处。以后随时能改。

选集中放、又有另一块大容量硬盘的，可以再问一句：做完很久的大件要不要挪过去。要的话加 `--archive-dir <目录>`，目录须已存在、在本库外面。之后用 `tm.py archive-files` 看清单，用户同意后才真的移走。用法见 [GUIDE.md](GUIDE.md) 的「归档做完很久的成品」。

## 知识库怎么问

用用户的语言照下面的意思问，不用说内部字段名。三种选择、关闭的影响和以后能改这三点都要讲到。

> 要不要让我顺手整理一份长期知识库？它把以后还用得上的偏好、决定和经验整理成笔记，换个对话或换个 AI 也能查到。
>
> 1. **关闭（默认）**：只记任务、进度和当时的决定，不整理知识库。以后想找偏好或经验，要回头翻任务记录。
> 2. **从任务整理**：我只从任务记录里挑内容整理，不读聊天记录。其他文件每次都要你同意才导入。
> 3. **任务加指定资料**：在第 2 种之上，你长期同意导入的资料可以持续整理，不用每次再问。没指定的不读。
>
> 三种都不影响任务记录，也不会在后台自己运行。想定期整理，我可以帮你在客户端里设一个定时任务。开启后整理会多用一些 AI 额度。以后随时能改。晚点开启，已有的任务记录还能补整理，没记下来的内容补不回来。改回关闭，已有笔记不会删除。

| 用户选择 | 参数 |
|---|---|
| 关闭、跳过、没回答 | `--knowledge off` |
| 从任务整理 | `--knowledge cards` |
| 任务加指定资料 | `--knowledge extended`，并问清是哪些资料 |

用户只说「好」「可以」，分不清选哪种时，再确认一次，不要替用户选范围更大的。用户主动要求建知识库，算同意开启，只需确认资料来源。助手不得因为命令提示已关闭就自行开启。

## 原文层与未适配客户端怎么办

- 用 `--raw on` 开启原文层。即使长期知识库关闭，也能准备 `raw/cursors.json`。清洗后的纯文本原文可随你自己的私有 Git 仓库同步，不再默认被 `.gitignore` 排除（推送前仍须确认远端是私有仓库，且导出前已过滤凭据与 `<private>`）。`--raw off` 保留已有原文和游标。`--show` 会显示本机选项。可重复传入 `--raw-source` 和 `--raw-exclude` 来记录已确认的来源与排除标识。
- 首次安装应显式传入原文选择。为兼容已有自动化，首次命令省略 `--raw` 时，`--knowledge extended` 会准备原文层，其他知识库选项默认关闭。后续省略 `--raw` 会沿用本机记录，旧配置没有该字段时显示关闭。
- Claude Code、Codex、Antigravity CLI、OpenCode、Mira、Alma 和 OpenMausBot 的对话可以在整理时自动导出。内置适配器是 `adapters/export_openmausbot.py`（OpenMausBot）和 `adapters/export_clients.py`（其余六个），都只读原始历史。编程客户端按项目目录选，做法和限制见 [raw/guides/clients.md](raw/guides/clients.md)。先和用户定好导出哪些助手、从哪天开始、排除哪些，再登记：`python3 tools/setup.py --yes --knowledge extended --raw on --raw-auto openmausbot --raw-include <助手编号> --raw-since 2026-12-20`。`--raw-include` 和 `--raw-exclude` 都可重复，后者也能排除单个对话。之后每次 `context.py collect` 先导出新增对话再列入待整理，不用另设导出任务。没选过的助手不导出，会提醒先问用户。以前整理过的时间段，用 `--raw-review-since 日期` 只存不核对。`--raw-auto none` 关闭。
- 其他客户端和导出文件暂无内置适配器，例如 Cursor、Gemini CLI 或网页版导出，助手对照 [适配器说明](adapters/README.md) 的 9 字段统一 JSONL 协议，自行核实客户端的本机历史路径或官方导出方式，拟定只读导出和转换方案，保持原始历史文件不变。
- 先向用户说明来源路径或导出入口、选取的会话或时间范围和过滤规则。只取获准的会话，排除凭据、禁记内容和 `<private>` 片段，其余尽量原样保留。私密标签不成对时，只留能确定不私密的部分。用 `--dry-run` 做只读抽样核验，只查看合成样例或已获准读取的范围，并核对字段、锚点和过滤结果。用户确认方案和导出范围后，才写入 `raw/<source>/<YYYY-MM>.jsonl`。

## 固定岗位与限制

可复制 `agents/AGENT.template.md` 到 `agents/<短名>/AGENT.md`，只放长期职责、边界与署名。用 `python3 tools/setup.py --yes --role daily --out ../daily-entry --all-clients` 生成指向此库的三个入口，不覆盖不同内容。仅在单独空目录使用。全局配置保存在本机 `.tm-local.json`，各岗位共用同一目录时别轮流改默认署名。

可重复传 `--exclude` 指定本机禁止写入的字面词，本次给出的列表替换旧列表。词本身保存在本机配置里，敏感原文不要传给它。语义上的禁记、同义表达和操作权限由助手核实。受限信息需用独立目录和系统权限隔离。普通助手无需定期扫描知识库。

## 开启知识库后的选项

- 新建知识库会附带一页 `全局速览.md`，放所有助手都要知道的偏好和红线，控制在一屏内。助手先读它，再按目录挑页。
- 知识库不会自己长出来。平时对话只记任务卡，完整用法需要再安排一个整理步骤：用客户端的定时任务，让一个助手每周或每两天做一次，任务里写「做一次知识库整理，按 `AGENTS.md` 和 `agents/kb/AGENT.md` 的步骤做完，没有新内容就不用汇报」就够了。登记过自动导出的，这一步会先把新对话存下来，再对着原话补上漏记的。没有定时功能时，隔一阵说一句「整理一下知识库」即可。
- 第一次开启时按语言生成短页、档案目录和工作区入口。已经在用的知识库不会再添页面，也不改现有页面。
- 知识库默认只在这台设备。确认仓库是用户自己的私有仓库后，可用 `--knowledge-git on` 让它一起同步，换设备克隆下来就能用。提交过之后不能直接关，要撤出先问用户。`--kb-root` 指到别处的，每台设备各自指定。
- 老库可以加 `--baseline-existing`，将存量任务卡记为本次整理的基线，之后只收变化。交互开启时有存量卡会询问，默认记录基线。
- `--review-cadence session|weekly|manual` 只保存频率偏好，默认 `session`。用 `--show` 读回本机配置。
- 开了知识库，`setup.py --yes` 就会默认装好 Obsidian 图谱插件，不用另外问。它做两件事：设好图谱筛选、隐藏未解析链接；装上自带的插件「ContextSeed 图谱分堆」，让图谱按第一层文件夹分堆、上色，并放大首页和分类页。已有的筛选、配色、其他图谱设置和其他插件都保留，用户自己关掉的插件也不会重新打开。插件只改显示，不读写笔记，不联网。
  - 不用 Obsidian 的不受影响，只是知识库里多一个隐藏的 `.obsidian/` 文件夹。不想要就加 `--no-obsidian`，以后都不装，已经装上的在 Obsidian 里关掉。想重新打开，或把图谱筛选换成自带的，加 `--obsidian`。
  - 运行前请用户先关掉 Obsidian，开着时它可能把设置写回去。
  - 用 Obsidian 打开的必须是知识库文件夹本身（默认 `knowledge/`），不是整个 ContextSeed。
  - 第一次打开会问是否信任这个库的作者，要用户自己点「信任作者并启用插件」。选了限制模式的，到 设置 → 第三方插件 里关闭限制模式，再打开这个插件。AI 不能代点。
  - `.obsidian/` 不随 Git 同步，每台设备各运行一次。更新 ContextSeed 后再运行一次，插件才会更新。
