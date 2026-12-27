# bots：做出来的成品

选了“集中放”时，AI 做出来的报告、网页、图片和视频放在这里，按助手分目录：

    bots/<岗位短名或署名>/<这件事>/

做完用 `python3 tools/tm.py out 卡号 路径 --note 是什么` 登记，任务卡上就能看到它在哪。较长的文字说明写成文档，放 `docs/`，不放这里。代码仓库和工具固定的输出位置不用搬，登记路径即可。

**会不会同步**：登记过的文字文件（512 KB 以内）随仓库同步。图片、视频、大文件和文件夹只留在本机，要自己备份。不想离开本机的，登记时加 `--private`。

**归档**：做完很久的大件可以挪到另一块盘。

1. `python3 tools/setup.py --yes --archive-dir <目录>` 指定放哪里，只设一次。
2. `python3 tools/tm.py archive-files` 看清单，这一步不动文件。
3. 你同意后，加 `--run --authorized "原话或出处"`。它先复制、逐个核对，改好卡上的位置，再删原件。

归档后只剩归档盘上那一份，重要的请另外备份。

示例：[demo/restore-checklist.md](demo/restore-checklist.md)，和内置示例卡是一套，清理示例时会一起删掉。

## English

Finished files made by AI, one folder per assistant. Register each with `python3 tools/tm.py out CARD_ID PATH --note WHAT`. Small text files travel with the repository. Images, videos and large files stay on this device. `python3 tools/tm.py archive-files` lists old finished files that can move to another disk and changes nothing until you add `--run`.
