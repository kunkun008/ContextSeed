# tm.py 速查手册

仓库根目录执行 `python3 tools/tm.py <命令>`。Windows 可用 `python`。用 `python3 tools/tm.py <命令> -h` 查看完整参数。以下示例以 `<ID>` 表示实际任务 ID。

| 命令 | 常用参数或用途 |
| --- | --- |
| `setup` | 语言 `--lang zh\|en`、模式 `--mode bot\|solo`、单聊名 `--name`、本机根目录 `--ai-root`、`--remote` 或 `--no-remote` |
| `new` | `--domain misc --slug readme-review --title "Review the README" --owner alice-bot` |
| `write <ID> <小节> "内容"` | 进展用 `progress --evidence "依据"` 并标验证状态。决定用 `decision --reason "依据"` 记录原话。其余小节整节覆盖，多行可从标准输入传入 |
| `status <ID> key=value` | 调整状态、负责人或其他受支持字段。改状态用 `--expect-version` 传入 `brief` 首行版本 |
| `find [关键词]` | 可用 `--mine`、`--owner`、`--domain`、`--all`、`--body` |
| `brief <ID>` | 当前状态、接手必读及有效限制。`--decisions` 查原话和出处 |
| `claim <ID>` | 接手标准卡，自动记录原负责人并提醒对方 |
| `flag <ID> "内容"` | 提醒负责人 |
| `archive <ID>` | `--result done\|cancelled\|merged` |
| `check --task <ID> --strict` | 检查单卡格式和缺项 |
| `upgrade <ID>` | 由负责人将轻卡原地升级成标准卡 |
| `move <ID> --to <领域> --reason "原因"` | 移动卡片，ID 保持不变 |
| `index` / `agent-doc <岗位>` | 重建索引 / 查看岗位说明 |
| `sync` / `commit` | 重新同步 / 补提交，均需 Git |

多岗模式下写入使用 `--as <本人bot名>`。单聊模式使用 `setup --mode solo --name <名字>` 后可省略。轻卡适合单人短任务，写接手必读、用户决定、已排除或交给他人前先升级。完成时记录验收结论，清空阻碍并将下一步写为 `无` 或 `none`，再归档。仍有待办的任务留在原卡。

配置私有远端后，核心写命令默认自动同步。退出码 0 表示成功，1 表示拒绝或校验失败，2 表示参数错误，3 表示 Git 提交失败，4 表示同步失败且本地提交保留。ZIP 纯本地模式仅需要 Python。
