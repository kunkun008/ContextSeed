# 第一次使用

请让有权读写此目录的助手代办。可以直接说「我用几个对话写剧本，帮我在本机接着记，别读聊天记录」。不需要用户取岗位名、选内部字段、安装 Git 或提供模型账号。

1. 核对工作目录，读 `python3 tools/setup.py --show` 和 `python3 tools/tm.py --version`。`configured: false` 表示本机未初始化。已有设置优先沿用，旧工作库单独处理。不要覆盖现有入口或把一个旧库当空白模板。检查 `TM_ROOT`、`TM_ACTOR` 是否指向预期目录和身份。
2. 从说话习惯和工作安排推断。一个固定助手用 `solo`。开多个对话共同续做用 `shared`，建卡省略 `--owner`，共享卡归 `@shared`，操作保留实际署名。有固定分工用 `roles`，每个助手用自己的 `--as` 或环境变量 `TM_ACTOR`，建卡指明 `--owner`。混合场景可在 shared 下为少数卡指定负责人。切换模式不会批量改旧卡。
3. 默认本机、用户常用语言、知识关闭。用户允许只从卡片整理才用 `cards`，明确允许今后持续导入指定摘录才用 `extended`。仅授权单次文件时，保持 `cards`，用 `python3 tools/context.py collect --feed 文件 --once 授权出处`。敏感内容不保存。同目录知识默认在 `knowledge/`，外部位置用 `--kb-root`，切换只改指向。只问无法从现有信息判断且会改变数据去向或权限的问题。
4. 推荐用独立解压目录。若克隆了模板，先用 `--detach-origin` 断开模板，勿在有真实远端的旧库执行。只在核实目标为用户自己的私有仓库后使用 `--remote`。启用 Git 时写卡可能自动推送，GitHub 上名为 ContextSeed 或 agent-work 的推送目标会被拦截，私人仓库使用其他名称。地址拦截不能鉴别所有公开仓库。不要在地址、任务或命令中放凭据。
5. 用下方相符的一条配置，读回 `--show`。首张真实卡先查重。空白模板转自用时 `--clean-demo` 只清除内置且未改的示例，已修改或有新留言的保留。传 `--first-title` 建首卡也会清未改示例。演示和接手已有工作无需清理。用 `python3 tools/tm.py check --strict` 复核，原始示例刻意有未读提醒。

    python3 tools/setup.py --yes --mode solo --actor 助手 --lang 简体中文
    python3 tools/setup.py --yes --mode shared --actor 编剧对话 --knowledge cards --clean-demo
    python3 tools/setup.py --yes --mode roles --actor 协作示例 --knowledge off

配置会同步更新三个入口的语言约定。开局消息同时提到的任务也要接着处理。先查旧卡，按实际需要记下有待跟进、要保留的事，再用 `brief` 核对。只要求试用或查看时不要记入个人资料。

## 固定岗位与限制

可复制 `agents/AGENT.template.md` 到 `agents/<短名>/AGENT.md`，只放长期职责、边界与署名。用 `python3 tools/setup.py --yes --role daily --out ../daily-entry --all-clients` 生成指向此库的三个入口，不覆盖不同内容。仅在单独空目录使用。全局配置保存在本机 `.tm-local.json`，各岗位共用同一目录时别轮流改默认署名。

可重复传 `--exclude` 指定本机禁止写入的字面词，本次给出的列表替换旧列表。词本身保存在本机配置里，敏感原文不要传给它。语义上的禁记、同义表达和操作权限由助手核实。受限信息需用独立目录和系统权限隔离。普通助手无需定期扫描知识库。
