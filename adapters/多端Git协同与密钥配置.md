# Git 同步与凭据配置

首次接入可用 Python 和 ZIP 直接操作卡片。需要同步时，先安装 Git，准备空的私有仓库，在当前工作区运行：

```bash
python3 tools/tm.py setup --remote <私有仓地址>
python3 tools/tm.py sync
```

若由 ZIP 升级，`setup` 会初始化 Git 并按任务仓白名单创建首提交。同步前请把无关草稿移出工作区，或用本机 Git 排除规则忽略它们。之后在其他电脑克隆私有仓库，进入克隆目录即可使用。可再运行 `setup` 设置本机语言和身份，按回车会保留当前私有远端。

使用 Git 的 SSH 或凭据管理器。远端地址不带密码、访问令牌或查询参数。每次切换设备前，可用 `git remote -v` 检查抓取和推送地址。

核心写命令默认在提交后自动同步，先拉后推，同步失败退出码为 4，本地提交保留。先处理本机未提交改动或同步冲突，再运行 `python3 tools/tm.py sync` 重试。索引由 `python3 tools/tm.py index` 重建。纯本地使用可运行 `setup --no-remote`。
