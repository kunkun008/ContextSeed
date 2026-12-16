# 任务产物存放区

这里存放任务生成的截图、报告、导出文件和脱敏后的长日志。目标、进度、用户决定和下一步仍写进任务卡。

建议按领域和任务编号建目录。例如，备份演练的报告可以放在：

    artifacts/demo/demo-20261210-backup-audit/report.pdf

在任务摘要的「产物」行写上相对路径和用途，方便接手者按需打开。

**默认只有本说明随 Git 同步。** 新增的产物会被忽略，换机或重新克隆后需要从自己的备份恢复。需要多人共享时，请另存到有权限控制的共享位置，并在卡片注明获取方式。

不要放入凭据、未脱敏日志或个人敏感信息。Git 忽略规则不提供加密保护，也不会自动取消已跟踪的文件。

## English

Store reports, screenshots and sanitized exports under a domain and task ID. Record the relative path and purpose in the task summary. Git tracks this guide only by default. Back up your files separately. Keep secrets and sensitive data out of this directory.
