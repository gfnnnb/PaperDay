<div align="center">

**简体中文**　·　[English](README.en.md)

![PaperDay · 每天一篇，读懂前沿研究](docs/images/cover.jpg)

**从你关注的顶会里挑一篇论文。先看中文亮点，想深入再翻译、精读。**

<a href="https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg"><img src="docs/images/macos.png" width="189" alt="下载 macOS 14 及以上 Apple 芯片版（DMG）"></a> &nbsp; <a href="https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip"><img src="docs/images/windows.png" width="189" alt="下载 Windows x64 版（ZIP）"></a>

[安装指南](docs/quickstart.md)　·　[版本说明](https://github.com/gfnnnb/PaperDay/releases/latest)　·　[文件校验](https://github.com/gfnnnb/PaperDay/releases/latest/download/SHA256SUMS.txt)　·　[MIT 开源](LICENSE)

</div>

## 今天读哪一篇？

比如你在做长视频问答，想知道模型怎样从一小时的视频里找到能回答问题的几帧。输入「长视频问答，关键帧选择」，选好会议，PaperDay 会从候选论文中推荐一篇，用中文概括亮点和摘要。

![macOS 项目书库，左侧按项目整理译文，右侧是论文亮点、中文摘要和阅读操作](docs/images/library.jpg)

**先决定值不值得读。** 可以选择 NeurIPS、ICLR、CVPR、ICML 和 KDD，也可以直接导入已有论文的链接。点「不感兴趣」可隐藏这篇论文，文件和进度仍会保留。

**按需要读深一点。** 翻译会生成可搜索的中文 PDF，尽量保留分栏、图表和公式。精读会整理实验、对比基线和结果，附上原文页码，方便核对。自动下载受限时可以手动关联 PDF。

**读完，放回项目里。** 阅读中的论文排在前面。标为已读后，文献记录和已有文件按项目归档。回到项目时就能接着读未完成的论文。

<details>
<summary>展开中文 PDF 样张，查看插图、表格和公式</summary>

使用预置中文文稿和虚构数据，通过 PaperDay 3.0.1 排版生成。样张仅展示版式。

![中文 PDF 样张，标出小球触地前后的关键帧，并用公式和表格解释证据覆盖率](docs/images/sample.jpg)

</details>

## 选择适合你的版本

| | [macOS 原生版](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg) | [Windows 轻量版](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip) |
| --- | --- | --- |
| 安装 | Apple 芯片，macOS 14 及以上。打开 DMG 拖入「应用程序」 | x64。完整解压 ZIP，双击 `PaperDay.exe` |
| 推荐 | 手动推荐，或自选时间每天一篇 | 手动推荐 |
| 阅读 | 本机打开 PDF，可优先使用 WPS | 在浏览器查看或下载 PDF |
| 整理 | 项目归档、已译待读、收藏、Obsidian 笔记 | 项目归档、待读、隐藏与恢复 |
| 详细操作 | [Mac 使用指南](docs/guide.md) | [Windows 使用指南](docs/windows.md) |

<details>
<summary>查看 Windows 轻量版书库</summary>

![Windows 轻量版的待读论文、研究亮点、PDF 和归档操作](docs/images/windows.jpg)

</details>

<details>
<summary>查看 Mac 首页与今日推荐</summary>

![Mac 首页示例，在已设定的每日推荐下继续阅读](docs/images/home.jpg)

</details>

*截图中的论文和项目均为虚构示例。*

## 第一次使用

1. 两个安装包均内置 Codex、翻译工具、中文字体和排版引擎，无需编译。Windows 版未签名，Mac 版使用临时签名、未经公证。请先核对[下载来源与校验值](docs/quickstart.md)。
2. 点击「登录 Codex」，在浏览器里用 ChatGPT 授权。已有有效登录可直接使用。导入链接、浏览书库和归档无需登录。
3. 设置方向和项目，手动推荐一篇。Mac 定时推荐默认关闭，开启后需要 Mac 已登录、联网且 Codex 登录有效。

书库保存在本机。推荐会向 Codex 发送方向和候选题录、摘要。翻译和精读经确认后会分批发送提取的正文，并使用订阅额度。请只提交有权分享的内容。扫描件需先做 OCR，关键数字及公式请核对原文。详见[数据与隐私](docs/privacy.md)。

## 开源与反馈

PaperDay 采用 [MIT 许可证](LICENSE)。欢迎[反馈问题或建议](https://github.com/gfnnnb/PaperDay/issues)，也欢迎参考[构建与测试](docs/development.md)参与开发。提交截图前请遮住私人论文、项目名和账号信息。第三方组件沿用[各自的许可](docs/components.md)。
