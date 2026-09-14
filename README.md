# 个人文件备份与恢复

这是 liucg9923 的私有文件备份仓库。

- `files/`：按本机“学习、科研、生活”结构保存的文本、代码和管理脚本快照。
- `manifest.json`：逐文件来源、大小和 SHA-256，以及 Git 排除清单。
- 笔记主库：[obsidian-vault](https://github.com/liucg9923/obsidian-vault)。
- 历史代码：[history-archive](https://github.com/liucg9923/history-archive)。
- PDF、Office、视频、图片、数据库、虚拟机、原有 Git 仓库历史等在 iCloud Drive 的“本机资料备份”。

## 新电脑恢复

1. 登录原 Apple 账号，下载 iCloud Drive／本机资料备份全部内容。
2. 阅读其中“恢复说明.md”，使用恢复密钥文件和 restic 将指定快照恢复到一个新目录。
3. 克隆本仓库以及 obsidian-vault，可单独恢复文本和笔记。
4. 核对清单后再归位。不要直接覆盖新电脑上的同名文件。

## 运行策略

本机先创建一致性数据库导出和 restic 快照，再把不可变备份对象复制到 iCloud。复制不删除云端已有对象。Git 提交不强推，不改写历史，不自动拉取合并覆盖源文件。iCloud 上传完成需要另外检查；本地写入云盘目录不代表已上传成功。

恢复密钥不进入 GitHub；位于个人 iCloud 备份目录中。账号访问权限是这份备份的主要保密边界。
