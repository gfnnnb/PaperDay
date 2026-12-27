# PaperDay Lite · Windows 轻量版

在本机浏览器里挑一篇论文，先看中文亮点和摘要，感兴趣再打开 PDF。读完后，文献记录会按项目归档。

## 下载安装

**Windows x64 预览包**　登录 GitHub，打开 [PaperDay 构建记录](https://github.com/gfnnnb/PaperDay/actions/workflows/check.yml?query=branch%3Amain)。选择最新一次绿色通过的 `main` 构建，在页面下方的 **Artifacts** 下载 **PaperDay-Windows-x64**。解压后双击 `PaperDay.exe`，无需另装 Python。预览包未做 Windows 代码签名，请核对仓库和构建来源。[GitHub 下载说明](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)

**用源码启动**　如果没有 GitHub 账号，或构建产物已过期，可直接[下载源码 ZIP](https://github.com/gfnnnb/PaperDay/archive/refs/heads/main.zip)，完整解压。安装 [Python 3.11 或更新版本](https://www.python.org/downloads/windows/)，确保终端能运行 `py -3` 或 `python`，双击根目录的 `PaperDay.cmd` 即可。无需安装第三方 Python 包。

浏览器会自动打开。使用时保留命令行窗口。如果页面没打开，把窗口中显示的 `http://127.0.0.1` 开头的完整地址复制到浏览器。退出时在命令行按 `Ctrl+C`。每次启动会生成新地址，请从程序启动，不要收藏旧地址。

## 第一次使用

1. **已有论文**　点「导入链接」，粘贴 arXiv、DOI 或 OpenReview 链接，填写项目名。程序向论文来源查询题录，不调用模型。若查询失败，可以补填标题。导入的论文显示来源提供的摘要。
2. **想找新论文**　先在 Windows 本机安装 [Codex CLI](https://developers.openai.com/codex/cli/)，在终端运行 `codex login` 并选择 ChatGPT。用 `codex login status` 检查登录，再重启 PaperDay。仅在 WSL 内安装的命令无法由 Windows 版直接使用。
3. **推荐一篇**　输入方向和项目，选择年份和会议。点击「推荐一篇」后联网查询会议目录，Codex 会处理研究方向、候选题录与可用摘要，可能使用订阅额度。若没有匹配的新论文，可更换年份或缩短关键词。
4. **阅读**　推荐结果先展示论文亮点和中文摘要。点「打开 PDF」或「查看原文」会在浏览器打开来源链接并把未读论文标为阅读中。受限论文可能需要登录来源网站。关键数字请核对原文。
5. **整理**　「读完并归档」将论文从待读移入对应项目，可在「已归档」点「移回待读」。不感兴趣的推荐可以隐藏，在「已隐藏」中恢复。项目筛选和搜索可配合使用。

## 文件在哪里

在资源管理器地址栏输入 `%LOCALAPPDATA%\PaperDay` 即可打开书库。备份时先退出程序，再复制整个目录。归档记录保存在 `archive\已归档\项目名\文献记录` 下。移回待读时会保留已有的 Markdown 文件。

浏览器下载的 PDF 仍在浏览器指定的下载目录。轻量版不管理原文文件，不提供定时任务、全文翻译或精读。两端书库各自保存在本机。

若检测不到 Codex，可在 Windows 终端运行 `where.exe codex` 检查路径。联网获取会议目录还需系统自带的 `curl.exe`。如果程序已退出，请重新运行启动文件后再操作。

[返回项目首页](../README.md) · [数据与隐私](privacy.md) · [开发与测试](development.md)
