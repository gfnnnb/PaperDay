# 依赖与素材

PaperDay 主项目尚未选定许可证。下面的组件各自保留来源和许可信息。

- [paper-translate-html](https://github.com/gfnnnb/paper-translate-html) 的 [MIT 许可声明](../src/paper-translate-html/LICENSE) 随组件保留。内置版本基于同一项目后续的本地排版实现，包含原稿分栏、图表与公式校验的改动。仅收录运行时所需的脚本、样式和翻译规则，未打包个人设置、独立工作流或示例论文。使用独立的内置版本，更新电脑上的 Skill 不会自动改变 PaperDay 的行为。
- PDF 处理依赖 [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) 及 MuPDF。上游提供 AGPL 和商业许可两种方案。正式发布前需要结合实际集成和分发方式确认许可方案。源码包不附带 Python 二进制、字体或第三方库的安装目录。
- PDF 工具还使用 Pillow 和 ReportLab。翻译排版需要 Node.js、marked、KaTeX、Playwright 和本机 Chrome。版本约束及锁文件在 [scripts](../scripts/) 中。第三方依赖通过安装脚本在本机安装。
- 应用背景的创作说明见 [Art](../Art/README.md)。应用图标由 [Swift 源码](../src/Icon.swift) 构建。文档图片来自原生界面的虚构示例。
- Codex、ChatGPT、WPS、Obsidian 与 Chrome 由用户另行安装或登录。PaperDay 不分发其安装包或账号凭据。
- Windows 轻量版的源码入口只需要 Python 标准库。预览包由 [PyInstaller](https://pyinstaller.org/en/v6.16.0/usage.html) 构建，包含 Python 运行时。Pillow 仅用于构建图标，打包时排除 Pillow、PyMuPDF 和 ReportLab。
