![PaperDay · 每天读一篇，按项目整理](docs/images/cover.jpg)

<div align="center">

**[下载 Windows x64 · ZIP](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip)　　[下载 macOS · Apple 芯片 · DMG](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg)**

[MIT 开源许可](LICENSE)　·　[发行说明](https://github.com/gfnnnb/PaperDay/releases/latest)　·　[Windows 指南](docs/windows.md)　·　[Mac 指南](docs/guide.md)　·　[数据与隐私](docs/privacy.md)　·　[开发与测试](docs/development.md)

</div>

**今天，哪篇论文值得读？** 给 PaperDay 一个研究方向，比如「长视频问答中的关键帧选择」。它会从你选的会议里挑一篇，先用中文讲清楚作者做了什么、发现了什么。想深入就打开原文，读完归入对应项目。

*One paper at a time. Discover research from top conferences, read highlights in Chinese, and keep a local archive for each project.*

## 从一篇开始

| | Windows 轻量版 | macOS 原生版 |
| --- | --- | --- |
| 发现 | 手动推荐一篇、粘贴论文链接 | 手动或每日定时推荐、导入链接或 PDF |
| 阅读 | 中文摘要、全文翻译、实验精读、浏览器查看 PDF | 同样支持翻译和精读，可优先用 WPS 打开 |
| 整理 | 阅读中优先、隐藏不感兴趣的推荐、按项目归档 | 另有已译待读列表、收藏和 Obsidian 笔记 |
| 安装 | 解压 ZIP，双击 `PaperDay.exe` | macOS 14+，打开 DMG 后将 App 拖入「应用程序」 |

两版都可以选择 **NeurIPS、ICLR、CVPR、ICML、KDD**。手动导入链接、浏览书库和归档无需登录模型。**3.0 安装包已内置 Codex 和文档工具**，点「登录 Codex」并用 ChatGPT 授权后即可推荐、翻译和精读。已有有效登录可直接使用。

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

## 安装与使用

- **Windows x64**　[下载 ZIP](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip)，全部解压后双击 `PaperDay.exe`。保留同目录文件和命令行窗口，浏览器里即可阅读。
- **Apple 芯片 Mac · macOS 14+**　[下载 DMG](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg)，把 PaperDay 拖入「应用程序」后启动。更新前请先退出旧版。

从 [Releases](https://github.com/gfnnnb/PaperDay/releases/latest) 下载安装包无需编译，也无需另装 Python、Node.js、Chrome 或翻译 Skill。Windows 版未做代码签名，Mac 版临时签名、未经 Apple 公证。请核对下载来源与校验值。遇到 macOS 提示时可参考 [Apple 安全说明](https://support.apple.com/zh-cn/102445)。

点「登录 Codex」后在浏览器完成 ChatGPT 登录。选一篇论文，确认翻译或精读。PaperDay 会尝试获取原文，受限来源可以手动补选 PDF。中文版尽量保留单双栏、原图表和公式，精读报告标出关键实验、对比基线和证据页码。已有成品可直接阅读。

需要自己构建或维护旧版运行环境时，请看[开发与测试](docs/development.md)。

## 使用前须知

- 书库保存在本机。推荐使用研究关键词、候选题录和摘要。翻译与精读在确认后将可提取的论文文字发给 Codex，可能使用订阅额度。请只处理有权分享的内容。
- Windows 书库在 `%LOCALAPPDATA%\PaperDay`。macOS 新用户的项目和归档在 `~/Documents/PaperDay/`。可选的 Obsidian 自动写入默认关闭。详见[数据与隐私](docs/privacy.md)。
- 受限来源可能要求手动下载。扫描件需先做 OCR。模型可能误读图表、公式或指标，重要结论请回看原文。

## 开源许可

PaperDay 采用 [MIT 许可证](LICENSE)。欢迎使用、修改和再发布，也可以用于商业项目。复制或分发本软件或其实质性部分时，请保留版权和许可声明。第三方组件按[各自的许可证](docs/components.md)分发。
