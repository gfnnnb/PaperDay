![PaperDay · 每天读一篇，按项目整理](docs/images/cover.jpg)

<div align="center">

**[下载 Windows x64 · ZIP](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip)　　[下载 macOS · Apple 芯片 · DMG](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg)**

[发行说明](https://github.com/gfnnnb/PaperDay/releases/latest)　·　[Windows 指南](docs/windows.md)　·　[Mac 指南](docs/guide.md)　·　[数据与隐私](docs/privacy.md)　·　[开发与测试](docs/development.md)

</div>

**今天，哪篇论文值得读？** 给 PaperDay 一个研究方向，比如「长视频问答中的关键帧选择」。它会从你选的会议里挑一篇，先用中文讲清楚作者做了什么、发现了什么。想深入就打开原文，读完归入对应项目。

*One paper at a time. Discover research from top conferences, read highlights in Chinese, and keep a local archive for each project.*

## 从一篇开始

| | Windows 轻量版 · 预览 | macOS 原生版 |
| --- | --- | --- |
| 发现 | 手动推荐一篇、粘贴论文链接 | 手动或每日定时推荐、导入链接或 PDF |
| 阅读 | 中文摘要、论文亮点、浏览器打开原文 | 另有中文 PDF 翻译、实验精读和 WPS 打开 |
| 整理 | 阅读中优先、隐藏不感兴趣的推荐、按项目归档 | 另有已译待读列表、收藏和 Obsidian 笔记 |
| 安装 | 解压 ZIP，双击 `PaperDay.exe` | macOS 14+，打开 DMG 后将 App 拖入「应用程序」 |

两版都可以选择 **NeurIPS、ICLR、CVPR、ICML、KDD**。手动导入链接、浏览书库和归档无需登录模型。AI 推荐使用本机已通过 ChatGPT 登录的 [Codex CLI](https://developers.openai.com/codex/cli/)。

## 读到哪里，一眼就知道

待读列表把阅读中的论文排在前面。读过的标为已读，没兴趣的可以隐藏。下次打开项目时，接着上次的进度读。

![macOS 项目视图，左侧是已译待读论文，右侧是中文亮点与摘要](docs/images/library.jpg)

<details>
<summary>查看 macOS 首页与阅读流程</summary>

![PaperDay 原生首页，展示今日论文和常用入口](docs/images/home.jpg)

- 选择方向、会议或期刊。首次启动时定时推荐关闭。
- 先读摘要，感兴趣再下载或关联原文。翻译尽量保留分栏、图表和公式。精读整理关键实验、对比基线和原文页码。
- 项目页只显示已翻译且还没读完的论文。读完后，文献记录和已有文件按项目归档。改回未读可以撤销自动归档，磁盘文件会保留。

两张界面图均来自 macOS 原生应用，项目和论文为虚构示例。

</details>

## Windows 轻量版

[下载 Windows x64 轻量版](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip)，解压后双击 `PaperDay.exe`，在默认浏览器里使用。无需安装 Python，使用期间请保留命令行窗口。预览包未做 Windows 代码签名。书库保存在本机，不创建定时任务。

[查看下载入口、首次推荐和存储位置 →](docs/windows.md)

## macOS 原生版

[下载 Mac 版](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg)，打开磁盘映像，将 **PaperDay** 拖到 **Applications（应用程序）**，再从「应用程序」启动。支持 Apple 芯片和 macOS 14 及以上。基础书库、浏览器查看原文和推荐引擎已打包，无需安装 Xcode 或 Python。AI 推荐需要另行登录 Codex。

应用采用临时签名，未经过 Apple 公证。遇到系统提示时，请先核对下载来源并阅读 [Apple 的安全说明](https://support.apple.com/zh-cn/102445)。

### 可选的 PDF 工具

如需本机 PDF 处理、精读或翻译，从[与你的版本对应的 Release](https://github.com/gfnnnb/PaperDay/releases/latest) 下载并解压 **Source code (zip)**，在源码根目录按下表安装文档依赖，无需重新构建应用。

<details>
<summary>开发者从源码构建 macOS 应用</summary>

在 Apple 芯片 Mac 上准备带 macOS 26 或更新 SDK 的 Xcode 或命令行工具，确认系统提供 `/usr/bin/python3`。在解压后的源码根目录运行以下命令。

```sh
./build.sh
open build/PaperDay.app
```

源码构建的开发版使用系统 Python。若要开启定时，请先把应用放在固定位置，再从该位置启动。

</details>

| 想使用的功能 | 需要的准备 |
| --- | --- |
| 论文库、链接导入、筛选和归档 | 直接安装即可。链接导入会联网查询题录 |
| AI 推荐 | 安装 Codex CLI 并用 ChatGPT 登录。可以先在终端运行 `codex login status` 检查 |
| 导入、下载和阅读 PDF，生成精读笔记 | 用 Python 3.11 或更高版本运行 `./setup.sh pdf`。生成精读还需要 Codex |
| 翻译成中文 PDF | 安装 Python 3.11+、Node.js 20+、npm 和 Google Chrome，运行 `./setup.sh`，然后用 `./setup.sh check` 验证。翻译需要 Codex |

完整安装包含 PDF 工具。若系统的 `python3` 版本较旧，可用 `PYTHON=python3.12 ./setup.sh` 指定解释器。安装脚本只在用户目录创建独立环境。应用内置 [paper-translate-html 的排版组件](src/paper-translate-html/)，无需另装个人 Skill。

## 使用前须知

- 书库保存在本机。推荐使用研究关键词、候选题录和摘要。翻译与精读在确认后将可提取的论文文字发给 Codex，可能使用订阅额度。请只处理有权分享的内容。
- Windows 书库在 `%LOCALAPPDATA%\PaperDay`。macOS 新用户的项目和归档在 `~/Documents/PaperDay/`。可选的 Obsidian 自动写入默认关闭。详见[数据与隐私](docs/privacy.md)。
- 受限来源可能要求手动下载。扫描件需先做 OCR。模型可能误读图表、公式或指标，重要结论请回看原文。
- 主项目许可证尚未确定。组件来源与各自的许可说明见[依赖与素材](docs/components.md)。
