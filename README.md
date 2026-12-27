<div align="center">

# PaperDay

每天读一篇，按项目积累自己的论文库。

**macOS 14+ · Apple 芯片 · SwiftUI · 中文阅读**

[快速开始](#快速开始) · [使用指南](docs/guide.md) · [数据与隐私](docs/privacy.md) · [开发与测试](docs/development.md)

</div>

![PaperDay 首页，展示今日论文和常用入口](docs/images/home.jpg)

PaperDay 从你指定的会议和方向挑选论文。先看中文摘要和亮点，感兴趣再翻译或精读。项目里只展示已经翻译、还没读完的论文，读完后自动归档。

## 一篇论文的阅读流程

1. **选方向**　选择 NeurIPS、ICLR、CVPR、ICML 或 KDD，填入研究关键词和项目名。可以手动获取一篇，也可以设定每天的推荐时间。
2. **快速判断**　先看基于公开摘要整理的亮点。不感兴趣就隐藏，已经读过就归档。想继续读时再下载 PDF，也可以关联本机原文。
3. **按需阅读**　翻译生成可搜索的中文 PDF，尽量保留单双栏、图表和公式。精读单独整理实验、基线和原文页码。PDF 优先用 WPS 打开，也支持系统默认阅读器。
4. **按项目整理**　阅读中的论文排在前面。标为已读后，文献记录和已有文件会按项目归档。改回未读可撤销自动归档，手动归档和磁盘文件会保留。

![项目视图，左侧为已译待读列表，右侧为论文亮点和中文摘要](docs/images/library.jpg)

两张示意图都由应用的原生界面生成。论文和项目是虚构示例，首次启动时定时推荐关闭。

## 快速开始

在 Apple 芯片 Mac 上准备带 macOS 26 或更新 SDK 的 Xcode 或命令行工具，确认系统提供 `/usr/bin/python3`。在解压后的源码根目录运行以下命令。

```sh
./build.sh
open build/PaperDay.app
```

这是本地编译、临时签名的应用，尚未公证。首次构建无需 Codex 登录。若要开启定时，请先把应用放在固定位置，再从该位置启动。

| 想使用的功能 | 需要的准备 |
| --- | --- |
| 论文库、链接导入、筛选和归档 | 基础构建即可。链接导入会联网查询题录 |
| AI 推荐 | 安装 Codex CLI 并用 ChatGPT 登录。可以先在终端运行 `codex login status` 检查 |
| 导入、下载和阅读 PDF，生成精读笔记 | 用 Python 3.11 或更高版本运行 `./setup.sh pdf`。生成精读还需要 Codex |
| 翻译成中文 PDF | 安装 Python 3.11+、Node.js 20+、npm 和 Google Chrome，运行 `./setup.sh`，然后用 `./setup.sh check` 验证。翻译需要 Codex |

完整安装包含 PDF 工具。若系统的 `python3` 版本较旧，可用 `PYTHON=python3.12 ./setup.sh` 指定解释器。安装脚本只在用户目录创建独立环境。应用内置 [paper-translate-html 的排版组件](src/paper-translate-html/)，无需另装个人 Skill。

## 使用前须知

- 书库保存在本机。推荐使用研究关键词、候选题录和摘要。翻译与精读在确认后将可提取的论文文字发给 Codex，可能使用订阅额度。请只处理有权分享的内容。
- 新用户的项目和归档在 `~/Documents/PaperDay/`。可选的 Obsidian 自动写入默认关闭。详见[数据与隐私](docs/privacy.md)。
- 受限来源可能要求手动下载。扫描件需先做 OCR。模型可能误读图表、公式或指标，重要结论请回看原文。
- 主项目许可证尚未确定。组件来源与各自的许可说明见[依赖与素材](docs/components.md)。
