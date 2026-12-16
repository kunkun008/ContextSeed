# 设置

两种方式任选一种。设置只写本机的 `.tm-local.json`，不进 Git，重跑会保留之前的选择。

## 方式一：让 AI 帮你设置

在仓库根目录打开你的 AI 客户端（Claude Code、Codex、Gemini CLI 等），说「帮我设置 agent-work」。

**给 AI 的步骤**：一次只问一个问题，给出默认值；用户答「全默认」就全部用默认值。

1. 语言：中文还是英文？（默认中文 `zh`）决定你回复和写卡用的语言。
2. 使用方式：一个人和一个 AI 用（`solo`），还是多个 bot 分岗位协作（`bot`）？（默认 `bot`）选 `solo` 时再问用户希望在卡上署什么名字。
3. 同步：只在这台电脑用，还是要在多台电脑间同步？（默认只在本机）要同步时请用户给一个**空的私有** Git 仓库地址，不要用公开仓库。
4. 多岗模式下，问是否需要岗位指针（默认需要）：需要就把下面「岗位指针」一段填好岗位名和本机路径，交给用户粘贴到客户端的常驻指令里。

然后运行，并把输出念给用户：

```bash
python3 tools/tm.py setup --lang <zh|en> --mode <bot|solo> [--name <名字>] (--no-remote | --remote <私有仓库地址>)
python3 tools/tm.py setup --show
```

最后建议用户建第一张卡试一下（见 README 的「三步上手」）。

## 方式二：自己在终端设置

```bash
python3 tools/tm.py setup          # 逐项提问，回车用默认值
python3 tools/tm.py setup --show   # 查看当前设置
```

- 从 ZIP 解压的目录也能直接用，只需要 Python 3.9+。
- 以后要同步：准备一个空的私有仓库，运行 `setup --remote <地址>`，再运行 `python3 tools/tm.py sync`。其他电脑克隆这个私有仓库后再跑一次 `setup`。
- 从公开模板 clone 下来的副本，远端留空会移除继承的 `origin`，避免把自己的任务推到公开仓库。
- 远端地址里不要带密码或令牌，用 SSH 或系统的凭据管理器。

## 岗位指针（多岗模式）

在客户端的常驻指令（如 SOUL、system prompt）里保留原有的权限边界，只补这两句：

> 岗位是「<bot名>」。在 <本机仓库路径> 运行 `python3 tools/tm.py agent-doc "<bot名>"` 读岗位说明。
> 本会话首次处理岗位任务、上下文丢失或得知规则变更时才读；已读过则沿用。

还没写专属岗位说明的 bot 会读到 `agents/COMMON.md`。要写专属说明，复制 `agents/AGENT.template.md` 到 `agents/<短名>/AGENT.md` 再填。

## 路径

卡里的路径存成 `<AI根目录>/...`，每台电脑展开成自己的位置。AI 根目录默认是本仓库的上一级，可用 `setup --ai-root` 或环境变量 `TM_AI_ROOT` 修改。
