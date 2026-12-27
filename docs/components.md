# 依赖与素材

PaperDay 主项目采用 [MIT 许可证](../LICENSE)。自 3.0.1 起，Windows 解压目录和 Mac 应用的 `Contents/Resources` 下均包含 `LICENSE.txt`。第三方组件沿用各自的许可证，相关声明见 `NOTICES.txt` 和各组件目录。

## 3.0 发布包

仓库[中文封面](images/cover.jpg)、[英文封面](images/cover-en.jpg)和[双语分享图](images/social.jpg)使用 PaperDay 自有图标与程序绘制的纸页、曲线和背景。应用截图使用虚构项目。[排版样张](images/sample.jpg)由实际排版工具处理预置文本和演示数据生成。

- [Codex CLI](https://github.com/openai/codex/tree/rust-v0.180.0) 由官方 npm 平台包提取。随包保留 `tools/codex` 里的许可、NOTICE 和来源信息。只包含本应用所需组件，不提供语音功能。Windows 调整包内入口相对位置。用户通过官方登录流程使用自己的账号，安装包不含账号和密钥。
- [paper-translate-html](https://github.com/gfnnnb/paper-translate-html) 的 [MIT 许可](../src/paper-translate-html/LICENSE) 随内置版本保留。主程序传入 PDF 解析接口，继续使用该组件的分栏、图表、公式及完整性校验。安装个人 Skill 不会改变应用内的版本。
- [PDFium 与 pypdfium2](https://github.com/pypdfium2-team/pypdfium2)、[pdfminer.six](https://github.com/pdfminer/pdfminer.six)、[pypdf](https://github.com/py-pdf/pypdf)、Pillow 和 ReportLab 用于解析、渲染和导出。Python 运行时、PyInstaller 引导程序及 PDF 库的许可文件见 Windows 包根目录或 Mac 应用 `Contents/Resources` 下的 `NOTICES.txt`。
- [Node.js](https://nodejs.org/)、[Playwright](https://github.com/microsoft/playwright)、[Chromium](https://www.chromium.org/)、[marked](https://github.com/markedjs/marked) 和 [KaTeX](https://katex.org/) 用于本机排版。无头浏览器只用于打印本地文档，随包保留相应许可。各平台的工具目录包含 `runtime.json`，记录构建版本与上游地址。
- [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) 以 SIL Open Font License 1.1 分发。构建时从可变字体生成常规字重的静态文件，许可随附在 `tools/fonts/OFL.txt`。不复制开发机的商业字体。
- [应用背景](../Art/README.md)和[图标源代码](../src/Icon.swift)随仓库提供。示意图使用合成论文和项目。WPS、Obsidian、系统浏览器均由用户自行选择。

## 源码开发环境

源码模式保留旧版的可选 [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) 工具链。上游提供 AGPL 和商业许可选项。3.0 的完整发行包采用 PDFium，构建明确排除 PyMuPDF 和 MuPDF。依赖版本和构建脚本见 [scripts](../scripts/)。
