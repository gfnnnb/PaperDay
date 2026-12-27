# PaperDay · Windows 轻量版

[快速上手](quickstart.md) · [English quickstart](quickstart.en.md)

## 安装与登录

[下载 Windows x64 完整包](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip)，选择「全部解压」。进入解压目录，双击 `PaperDay.exe`。**请保留同目录的 `tools`、`paper-translate-html` 等文件。** 建议解压到较短的路径。更新时解压到新目录，已有书库会保留。

从 3.0.0 开始，发布包自带 Codex CLI、PDF 工具和排版引擎。无需另装 Python、Node.js、Chrome 或翻译 Skill。Windows 版未做代码签名，请核对[发布页面](https://github.com/gfnnnb/PaperDay/releases/latest)和文件校验值。

1. 默认浏览器打开后，点击右上角「登录 Codex」，用 ChatGPT 完成登录，再回到 PaperDay。已有有效的本机登录可以直接使用。
2. 使用期间请保留命令行窗口。若浏览器没有自动打开，请复制窗口里以 `http://127.0.0.1` 开头的完整地址。按 `Ctrl+C` 退出。每次启动会生成新地址。
3. 需要重新登录时，先检查系统默认浏览器能否打开。也可在解压目录的 PowerShell 中运行 `.\tools\codex\codex.exe login`，再重启 PaperDay。请勿分享登录链接、日志或账号文件。

## 找到并读完一篇论文

- **导入**　点「导入链接」，粘贴 arXiv、DOI 或 OpenReview 链接，填写项目名。查询题录不调用模型，若查询失败可以补填标题。
- **推荐**　输入方向和项目，选好年份与会议，点击「推荐一篇」。推荐结果首先展示中文亮点和摘要。若没有符合条件的新论文，可以更换年份或缩短关键词。
- **翻译和精读**　点击「翻译为中文」或「精读」，确认后才会分批发送论文内容。找不到可下载的原文时，手动选择有权使用的 PDF。等待完成后从「读中文版」或「看精读」打开成品，可用浏览器下载。已生成的文件可以重复查看。
- **整理**　「读完并归档」将论文移入对应项目，可在「已归档」中移回待读。隐藏的推荐也可以恢复。Windows 版只手动推荐，不会创建定时任务。

推荐、翻译和精读使用 Codex 订阅额度。部分来源需要在原站登录。扫描件请先做 OCR，重要数字和公式需回看原文。

## 文件在哪里

在资源管理器中打开 `%LOCALAPPDATA%\PaperDay`。备份时先退出程序，复制整个目录。已归档资料在 `archive\已归档\项目名`，移回待读时保留已有磁盘文件。浏览器另存的文件仍在你选择的下载目录。

[项目首页](../README.md) · [数据与隐私](privacy.md) · [源码运行与测试](development.md)
