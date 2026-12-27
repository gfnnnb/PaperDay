# PaperDay quickstart

[Project overview](../README.en.md) · [简体中文](quickstart.md) · **English**

PaperDay 3.0.1 has a Chinese interface. Enter a topic in English or Chinese to get a paper with Chinese highlights and a summary.

## Install and sign in

Both [release packages](https://github.com/gfnnnb/PaperDay/releases/latest) include Codex and the PDF tools. The Windows executable is unsigned. The Mac app has an ad hoc signature and is not notarized. Your system may show a warning. Verify the download source and compare the file’s SHA-256 hash with `SHA256SUMS.txt` on the release page before opening it.

- [**Download for Windows x64**](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip) — Extract the entire ZIP and double-click `PaperDay.exe`. Keep the adjacent folders in place and the console window open. If the browser doesn’t open, copy the full `http://127.0.0.1` address from the console. It changes each time you launch the app. Press **Ctrl+C** in the console to quit.
- [**Download for Apple silicon, macOS 14 or later**](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg) — Open the DMG, drag PaperDay into Applications, then launch it from there. If macOS blocks it, see [Apple’s guidance](https://support.apple.com/en-us/102445).

<details>
<summary>Verify your download</summary>

Open a terminal in the download folder. Run the command for your system and compare the result with the matching entry in [SHA256SUMS.txt](https://github.com/gfnnnb/PaperDay/releases/latest/download/SHA256SUMS.txt) for the same release. If the values differ, check the source and version before installing.

**Mac Terminal**

```sh
shasum -a 256 PaperDay-macOS-arm64.dmg
```

**Windows PowerShell**

```powershell
Get-FileHash .\PaperDay-Windows-x64.zip -Algorithm SHA256
```

</details>

Click **登录 Codex** (Sign in) to sign in with ChatGPT in your browser. PaperDay can reuse an existing Codex session. Importing links, browsing and archiving require no login.

## Find your first paper

On Windows, start on the home page. On Mac, open **调整条件** (Filters). Try `video question answering`, choose a year and select conferences from NeurIPS, ICLR, CVPR, ICML and KDD. Add a project name to group related papers. On Mac, set the count to one and click **保存设置** (Save settings). Then request a recommendation using the first row below.

| Action | Windows | macOS |
| --- | --- | --- |
| Recommend one paper | 推荐一篇 | 推荐 1 篇 |
| Translate into Chinese | 翻译为中文 | 翻译成中文 |
| Generate an experiment report | 精读 | 精读 |
| Attach a local PDF | 关联 PDF | … → 关联本机 PDF… |
| Mark as read and archive | 读完并归档 | Reading status → 标为已读并归档 |

No new matches? Try fewer keywords or an earlier year. You can also import an arXiv, DOI or OpenReview link.

![Sample Windows library. The left pane lists papers. Below the summary are buttons for the translated PDF, report and original.](images/windows.jpg)

## Read and archive

Choose translation or the experiment report, then confirm. If automatic retrieval fails, download an authorized copy from the publisher and attach it. Use a searchable PDF up to 100 MB. Scanned pages need OCR first.

Reopen saved results with **读中文版** (Chinese PDF) or **看精读** (Report). Check important figures, formulas and baseline comparisons against the original. Marking a paper as read archives its record and existing files by project. Find it under **已归档** (Archive). Returning it to the reading queue keeps the files on disk.

## Scheduling and privacy

Windows recommendations are manual. On Mac, daily recommendations are off by default and limited to the five conferences above. In **偏好设置** (Preferences), enable **每天推荐一篇**, choose a local time and save. Keep your Mac signed in and online. PaperDay skips days that already have a recommendation.

Recommendations send your topic and candidate metadata, including available abstracts, to Codex. Translation and reports send extracted text after confirmation. These actions use your subscription allowance. Only submit material you have permission to share.

Windows stores the library in `%LOCALAPPDATA%\PaperDay`. Mac stores it in `~/Library/Application Support/PaperDay/` and saves project and archive copies under `~/Documents/PaperDay/` on new installations.
