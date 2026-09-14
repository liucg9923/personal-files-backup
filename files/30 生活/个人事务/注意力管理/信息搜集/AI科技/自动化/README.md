# 自动刷新

当前采用 **Codex 当前任务的定时自动化**：每天上午 8:00（本机 `America/Los_Angeles` 时区）运行收集器，并读取报告中的“本次新增 A”和“采集健康”。

- 若出现新的 A 级条目、来源陈旧或采集失败，定时任务会明确提醒并给出原始链接。
- 没有新 A 且来源正常时，只报告“已刷新，无需关注”，不扩展成新闻摘要。
- 本地文件任务需要电脑开机且 Codex 桌面应用在运行；这是官方文档说明的运行条件。
- 无论定时任务是否运行，双击上一级 [刷新.command](../刷新.command) 都能手动更新。

曾尝试使用普通 macOS LaunchAgent，但实际验收得到 `Operation not permitted`：后台 `/usr/bin/python3` 被系统隐私控制阻止读取 Downloads。该 LaunchAgent 已停止且未留在可自动加载的位置；没有要求你给 Python 开 Full Disk Access。失败配置只保留为 `~/Library/LaunchAgents/com.liucg.ai-tech-radar.plist.disabled-20260825`，需要时可审计。

查看 [最新雷达](../报告/最新雷达.md) 的“采集健康”，可以确认自动化是否真正写回，而不是只看任务配置。
