# PaperDay 快速上手

[项目首页](../README.md) · **简体中文** · [English](quickstart.en.md)

第一次用，先试一次手动推荐就好。你可以先浏览中文亮点和摘要，再决定要不要生成全文翻译或精读报告。

## 下载与安装

| 系统 | 下载 | 怎么打开 |
| --- | --- | --- |
| Apple 芯片 Mac，macOS 14 及以上 | [下载 DMG](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-macOS-arm64.dmg) | 把 PaperDay 拖到「应用程序」，从该目录启动 |
| Windows x64 | [下载 ZIP](https://github.com/gfnnnb/PaperDay/releases/latest/download/PaperDay-Windows-x64.zip) | 选择「全部解压」，双击 `PaperDay.exe`，保留文件夹和命令行窗口 |

安装包已包含 Codex、中文字体和 PDF 排版工具。无需另装 Python、Node.js、Chrome 或翻译 Skill。Windows 版未签名，Mac 版使用临时签名、未经公证。请从 [GitHub Releases](https://github.com/gfnnnb/PaperDay/releases/latest) 下载，首次打开时如遇 Mac 安全提示，请参考 [Apple 的说明](https://support.apple.com/zh-cn/102445)。

<details>
<summary>如何核对安装包的 SHA-256 校验值？</summary>

在下载目录打开终端，按系统执行对应命令，将结果与[同一版本的 SHA256SUMS.txt](https://github.com/gfnnnb/PaperDay/releases/latest/download/SHA256SUMS.txt) 中对应文件的值比较。如果不一致，请暂停安装，核对版本和来源。

**Mac 终端**

```sh
shasum -a 256 PaperDay-macOS-arm64.dmg
```

**Windows PowerShell**

```powershell
Get-FileHash .\PaperDay-Windows-x64.zip -Algorithm SHA256
```

</details>

## 推荐第一篇

1. 点击「登录 Codex」，在浏览器中用 ChatGPT 完成授权。如果已登录，可以跳过。导入链接、浏览书库和归档无需登录。
2. Mac 点击「调整条件」，Windows 在首页直接填写。试试输入「长视频问答，关键帧选择」，把项目命名为「多模态学习」，再从 NeurIPS、ICLR、CVPR、ICML、KDD 中选择会议。
3. Mac 将篇数设为 1，点「保存设置」后选「推荐 1 篇」。Windows 直接点「推荐一篇」。如果没有找到匹配的论文，试着缩短关键词或换个年份。

![Mac 上的今日推荐示例，使用虚构论文和项目](images/home.jpg)

## 阅读与归档

| 想做什么 | Mac | Windows |
| --- | --- | --- |
| 读中文译文 | 翻译成中文 | 翻译为中文 |
| 核对关键实验、基线和页码 | 精读 | 精读 |
| 手动补选原文 | … → 关联本机 PDF… | 关联 PDF |
| 读完并按项目归档 | 阅读状态 → 标为已读并归档 | 读完并归档 |
| 暂时隐藏，保留文件 | 不感兴趣 | 不感兴趣 |

如果下载失败，请从你有权限访问的来源获取 PDF，再手动关联。使用有可选文字的 PDF，扫描件需先做 OCR。点击「读中文版」或「看精读」可再次打开已有结果。关键数字和公式请回看原文。

## 常见问题

- **Windows 启动后没弹出页面？** 复制命令行窗口中以 `http://127.0.0.1` 开头的完整网址到浏览器。每次启动网址都会变化。退出时在命令行按 Ctrl+C。
- **可以每天推荐吗？** Mac 打开「偏好设置 → 每天推荐一篇」，设定本地时间并保存。默认关闭。请保持 Mac 已登录且联网，Codex 登录有效。当天已有推荐会跳过。Windows 轻量版支持手动推荐。
- **论文会上传吗？** 文献库保存在本机。推荐会发送研究方向、候选题录和可用摘要。翻译和精读经确认后会分批向 Codex 提交正文，占用订阅额度。请只处理有权分享的内容。

[Mac 详细指南](guide.md) · [Windows 详细指南](windows.md) · [数据与隐私](privacy.md)
