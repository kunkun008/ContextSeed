# docs：较长的文档

任务卡放不下的内容写在这里，按卡号分目录：

    docs/<卡号>/research.md   调研：比较了什么，选哪个
    docs/<卡号>/plan.md       方案：打算怎么做
    docs/<卡号>/fix.md        排障：什么问题，怎么解决
    docs/<卡号>/notes.md      记录：讨论、想法，拿不准就放这里

运行 `python3 tools/tm.py doc 卡号 类别`，它会给出文件位置，已经有的就接着用。每张卡每类只留一份，关键结论仍写在卡上。文档随卡一起提交。

示例：[demo-20261210-backup-audit/plan.md](demo-20261210-backup-audit/plan.md)，和内置示例卡是一套，清理示例时会一起删掉。

`DESIGN.md`、`FEATURES.md`、`VISION.md` 和 `images/` 是 ContextSeed 自己的说明，不是任务文档。

## English

Longer documents live under `docs/<card id>/`, one per kind: research, plan, fix, notes. Run `python3 tools/tm.py doc CARD_ID KIND` to get the path. Keep the key conclusions on the card.
