# agent-work

**给 AI 用的任务卡。换一个 AI、换一台电脑、隔几天再回来，都能接着上次的进度做。**

[English](README.en.md)

## 解决什么问题

和 AI 做一件要好几天的事，常见的麻烦是：
- 新开一个会话，AI 不记得做到哪了，又从头问一遍；
- 从 Claude Code 换到 Codex，前面查清的事实、你拍板的决定都要重讲；
- 几个 AI 同时干活，互相覆盖，不知道谁在负责。

agent-work 把每件事记成一张 Markdown 任务卡，所有读写都通过一个 Python 脚本 `tools/tm.py`。新来的 AI 只要读一条 `brief`，就知道目标、做到哪、下一步和不能碰的东西。

## 一张卡长什么样

```markdown
- 目标：核对每周备份是否覆盖 docs/ 和 photos/，并抽一个文件试恢复
- 现状：清单里 docs/ 齐全，photos/ 少了 3 个文件
- 待验证假设：这 3 个文件被某条排除规则漏掉了
- 阻碍：无
- 下一步：对比 photos/ 源目录和备份清单
- 关键限制：不改备份配置
- 用户决定：见下方用户决定（原话 + 出处）
- 产物引用：无
```

从 [全局索引](INDEX.md) 开始，可查看 [进行中任务](memory/misc/active)、[归档](memory/misc/archive/2026-12) 和 [岗位](agents)。[示例说明](EXAMPLES.md) 列出交接过程。示例已在真实路径中，初始化后仍会保留。

## 特点

- **纯文本**：卡就是 Markdown 文件，人和 AI 都能直接读，可以放进 Obsidian。
- **不挑客户端**：Claude Code、Codex、Gemini CLI 或任何能跑命令的 AI 都能用。
- **零依赖**：只要 Python 3.9+；需要多台电脑同步时再装 Git。
- **防乱写**：进展和用户决定只追加、带时间和署名；一张卡同一时刻只有一个负责人；凭据不允许入库。
- **直接接手**：换 AI 时运行 `claim`，不用等前一个交出。

## 三步上手

```bash
# 1. 设置：--yes 全用默认值（中文、多岗、只在本机）；去掉 --yes 会逐项提问。也可以对 AI 说“帮我设置 agent-work”
python3 tools/tm.py setup --lang zh --yes

# 2. 建卡，记一条进展
python3 tools/tm.py new --domain misc --slug hello --title "第一张卡" --owner 小明助手
ID=misc-$(date +%Y%m%d)-hello
python3 tools/tm.py write $ID 进展记录 --as 小明助手 --evidence "跑了脚本" --verification 已验证 "第一步完成"

# 3. 换个 AI 接着做：先读 brief，再直接接手
python3 tools/tm.py brief $ID
python3 tools/tm.py claim $ID --as 小红助手
```

日常只用 8 个命令：`new` `write` `status` `find` `brief` `claim` `flag` `archive`，用法查 `python3 tools/tm.py -h`。

## 目录

```
AGENTS.md              AI 开工入口：5 条底线，告诉它去哪找（CLAUDE.md、GEMINI.md 指向它）
SETUP.md               设置说明，人和 AI 都能照着做
skills/task-memory/    什么时候建卡、什么时候写、怎么接手（skill）
agents/COMMON.md       没有专属岗位说明的 bot 读这一份
agents/<短名>/AGENT.md  岗位说明，空白模板为 agents/AGENT.template.md
模板/                   任务卡模板
memory/<领域>/          活跃任务和归档，含 misc 示例
tools/                 脚本，见下表
tests/                 自动测试
```

| 脚本 | 作用 | 谁用 |
|---|---|---|
| `tools/tm.py` | 唯一的日常命令：建卡、写卡、找卡、接手、归档、设置、同步 | 所有人 |
| `tools/rules.py` | 维护者改了 `rules/core.md` 后，用 `python3 tools/rules.py compile` 重新生成 AGENTS.md、CLAUDE.md、GEMINI.md | 改规则的人 |
| `tools/test_tm.sh` | 端到端测试 | 开发者 |

## 分层：每份文件只管一件事

| 文件 | 回答什么 | 什么时候读 |
|---|---|---|
| `AGENTS.md` | 底线是什么、去哪找 | 每次会话自动加载 |
| `agents/<短名>/AGENT.md` | 我是谁、负责什么、不能做什么 | 本会话第一次接岗位任务时 |
| `skills/task-memory/SKILL.md` | 什么时候建卡、写卡、接手、收尾 | 到了触发点时 |
| `tm.py -h` | 命令参数怎么写 | 真要用某个命令时 |

## 文档

- [SETUP.md](SETUP.md)：设置、多台电脑同步、岗位指针
- [命令速查](tools/tm.py速查手册.md)
- [任务卡格式 v1](rules/schema-v1.md)
- [更新记录](CHANGELOG.md)

## 测试

```bash
python3 -m unittest discover -s tests
bash tools/test_tm.sh        # 需要普通 git clone（不是 worktree）
```

## 许可

MIT，见 [LICENSE](LICENSE)。
