<!-- 由 tools/rules.py 生成 · rules_version=fcc2ba30ba9733de -->

# agent-work 开工入口

还没有 `.tm-local.json` 时，先按 `SETUP.md` 和用户完成设置。按 `.tm-local.json` 的 `lang` 回复用户并撰写卡片，未配置时跟随对话语言。

本会话首次处理岗位任务、上下文丢失或得知规则变更时，用 `python3 tools/tm.py agent-doc <bot名>` 读岗位说明，已读过则沿用。要开始、继续或记录一件跨会话的事时，按 `skills/task-memory/SKILL.md` 做；已知任务 ID 直接 `python3 tools/tm.py brief <ID>`。

1. 密码和密钥禁止写入任何文件或贴进聊天。其他凭据（含 Token、Cookie）、证件号和卡号不入库。
2. 非负责人用 `flag`；用户指定接手时用 `claim`。一张卡同一时刻由一个会话更新。
3. 任务卡和索引只通过 `tools/tm.py` 修改，不手改。
4. 不确定的事实或批准范围标待确认。
5. 改设备、服务、账号或正式数据前，核对有效限制和用户批准范围。

命令用法查 `python3 tools/tm.py -h` 和 `python3 tools/tm.py <命令> -h`。
