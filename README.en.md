<div align="center">

[简体中文](README.md)　·　**English**

![PaperDay — One paper worth reading.](docs/images/cover-en.jpg)

**Discover a paper, read it in Chinese, and file it with your project.**

<a href="https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg"><img src="docs/images/macos.png" width="189" alt="Download for Apple silicon, macOS 14 or later (DMG)"></a> &nbsp; <a href="https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip"><img src="docs/images/windows.png" width="189" alt="Download for Windows x64 (ZIP)"></a>

[Quickstart](docs/quickstart.en.md)　·　[Release notes](https://github.com/gfnnnb/PaperDay/releases/latest)　·　[Checksums](https://github.com/gfnnnb/PaperDay/releases/latest/download/SHA256SUMS.txt)　·　[MIT](LICENSE)

</div>

## What should I read today?

Suppose you’re working on video question answering. You want to know how a model finds the few frames that answer a question in an hour of footage. Enter `long video question answering, keyframe selection`, choose your conferences, and PaperDay uses Codex to recommend one paper and summarize its contributions in Chinese.

**PaperDay 3.0.1 has a Chinese interface.** You can search in English or Chinese. The [English quickstart](docs/quickstart.en.md) pairs each action with its Chinese button label.

![PaperDay on macOS with a project reading list, Chinese highlights and a summary of a sample paper](docs/images/library.jpg)

**Decide what to read.** Choose from NeurIPS, ICLR, CVPR, ICML and KDD, or import a paper by link. Hide a recommendation and keep its files and your reading progress.

**Check the evidence.** Request a searchable Chinese PDF that aims to preserve columns, figures, tables and equations. Or generate a report covering experiments, baselines and results, with page references back to the original. If the paper is behind a sign-in, you can attach your own PDF.

**Pick up where you left off.** Papers in progress appear first. When you mark a paper as read, PaperDay archives the record and existing files under its project.

<details>
<summary>Preview the Chinese PDF with a figure, table and equation</summary>

PaperDay 3.0.1 typeset this fictional example from prepared Chinese text. It demonstrates layout only.

![A Chinese sample page showing the frames just before and at impact, an equation and a comparison table](docs/images/sample.jpg)

</details>

## Choose your edition

| | [macOS native](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg) | [Windows Lite](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip) |
| --- | --- | --- |
| Install | Apple silicon, macOS 14+. Open the DMG and drag PaperDay into Applications. | x64. Extract the entire ZIP and run `PaperDay.exe`. |
| Recommendations | On demand or one per day at a time you choose | On demand |
| Reading | Open PDFs locally, with an option to use WPS | View or download PDFs in your browser |
| Library | Project archives, translated papers in progress, bookmarks and optional Obsidian notes | Project archives, reading queue and hidden papers |

<details>
<summary>See the Windows Lite library</summary>

![Windows Lite browser interface with papers in progress, a summary and PDF controls](docs/images/windows.jpg)

</details>

<details>
<summary>See a daily recommendation on Mac</summary>

![Mac home screen with a daily pick and a button to continue reading](docs/images/home.jpg)

</details>

*All papers and projects shown here are fictional examples.*

## Get started

1. Both downloads include Codex, the translation tools, Chinese fonts and the PDF renderer. No build step is required. Windows Lite is unsigned. The Mac app is ad hoc signed and has not been notarized. [Check the download and follow the installation guide](docs/quickstart.en.md).
2. Click **登录 Codex** and sign in with ChatGPT in your browser. PaperDay can reuse a valid Codex session. You can import links, browse and archive papers without signing in.
3. Set a topic and project, then request a paper. Daily recommendations on Mac are off by default. They require an active Mac login, an internet connection and a valid Codex session.

Your library stays on your computer. Recommendations send your topic, candidate metadata and available abstracts to Codex. Translation and reports send extracted text after confirmation. These actions use your subscription allowance. Only submit content you have permission to share. Scans need OCR first. Verify important numbers and equations against the original.

## Open source

PaperDay is available under the [MIT License](LICENSE). [Report a bug or suggest an improvement](https://github.com/gfnnnb/PaperDay/issues). Please remove private paper titles, project names and account details from screenshots. The [build instructions](docs/development.md) and [third-party notices](docs/components.md) are in Chinese.
