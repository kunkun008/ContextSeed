# 示例

本分支根目录是用本仓库的 `tm.py` 实际跑出来的小工作区，结构和你自己用时一样：

```
./
├── INDEX.md                              全局索引（工具维护）
├── agents/xiaohong/AGENT.md              接手岗位
├── agents/xiaoming/AGENT.md              一份岗位说明
└── memory/misc/
    ├── INDEX.md                          本领域索引
    ├── active/                           进行中的卡
    │   ├── 20261201-misc-核对每周备份.md    标准卡：小明建的，小红用 claim 接手
    │   └── 20261201-misc-检查-README-上手步骤.md   标准卡：进行中
    └── archive/2026-12/
        └── 20261201-misc-日志按日期重命名.md  轻卡：做完已归档
```

想看新 AI 接手时读到什么，在仓库根目录运行：

```bash
python3 tools/tm.py brief misc-20261201-backup-check
```
