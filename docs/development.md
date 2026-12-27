# 构建与测试

## Windows 轻量版

[本机服务](../windows/server.py) 只绑定回环地址，静态文件使用白名单。API 需要本次启动的令牌和同源请求。网页支持登录、推荐、链接导入、书库操作和按需处理文档。两端共用推荐和归档逻辑，文件锁与可执行文件查找见 [platform_io.py](../src/platform_io.py)。

使用 Python 3.11+，在仓库根目录执行以下命令。测试使用隔离的临时书库和模拟模型。最后一条命令会启动交互版。

```powershell
python -X utf8 -IB tests/test_platform.py
python -X utf8 -IB tests/test_windows.py
python -X utf8 -IB tests/smoke_windows.py PaperDay.cmd
.\PaperDay.cmd
```

构建完整包需要 Windows x64、Python 3.12 和 npm。在干净虚拟环境内运行以下命令。

```powershell
python -m pip install --only-binary=:all: -r scripts/standalone.txt
python -X utf8 -IB scripts/windows_zip.py
```

构建会在临时目录解压全新的 ZIP，启动测试并验证内置排版和精读。源码入口 `PaperDay.cmd` 使用本机依赖，不能代替完整包测试。

## macOS 原生版

面向 Apple 芯片 Mac，部署目标 macOS 14，构建需要包含 macOS 26 SDK 的 Swift 工具链。在源码根目录执行以下命令。

```sh
xcrun --sdk macosx --show-sdk-version
/usr/bin/python3 --version
./build.sh
```

脚本会编译应用及废纸篓辅助程序、生成图标、执行临时签名和校验，成功后替换构建目录里的旧版 PaperDay.app。不会安装应用、注册定时任务或下载依赖。

## 构建 macOS 发行包

在 Apple 芯片 Mac 上使用 Python 3.12 和 npm，在仓库根目录运行以下命令。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r scripts/standalone.txt
PYTHON="$PWD/.venv/bin/python" ./scripts/macos-dmg.sh
```

脚本将基础引擎打包为 `Contents/Helpers/PaperDayCore`，签名后在临时空书库运行同步检查，再创建并校验 `dist/PaperDay-macOS-arm64.dmg`。完整包使用内置运行时和 PDFium。构建不会修改本机已安装的应用或注册后台任务。

## 旧版源码模式的可选文档工具

旧版 `setup.sh` 会安装 PyMuPDF，它有独立的[许可条款](components.md)。分发完整包请使用上面的 PDFium 构建步骤。

只需要导入 PDF 和精读时运行 `PYTHON=python3.12 ./setup.sh pdf`。翻译需要完整工具、Node.js 20+、npm 和应用程序目录中的 Google Chrome。

```sh
PYTHON=python3.12 ./setup.sh
./setup.sh check
```

安装使用独立 Python 环境和 npm 锁文件，禁用第三方 npm 安装脚本。精读需要 macOS 字体 STHeiti Light、STHeiti Medium 和 Arial Unicode。第二条命令只检查本地依赖，未安装完整工具时会返回非零状态。

## 测试

测试中的论文和模型返回值均为合成内容。

```sh
export PAPERDAY_HOME="$(mktemp -d)"
/usr/bin/python3 -IB -m unittest discover -s tests -v
./tests/project-queue.zsh
```

系统 Python 缺少文档依赖时会跳过部分测试。安装完整工具后，可在同一终端用文档环境跑全部用例并检查是否有跳过项。

```sh
runtime="${PAPERDAY_RUNTIME:-$HOME/Library/Application Support/PaperDay/runtime}"
./setup.sh check
"$runtime/python/bin/python" -IB -m unittest discover -s tests -v
```

| 环境变量 | 用途 |
| --- | --- |
| `PAPERDAY_HOME` | 隔离书库、文献、缓存和归档，停用定时注册及正式 Obsidian 偏好。此变量不会禁止主动联网 |
| `PAPERDAY_BUILD_DIR` | 改用指定输出目录，默认使用源码下的 build |
| `PAPERDAY_RUNTIME` | 设置文档环境的绝对路径，安装和测试时保持一致。Finder 启动的应用通常不继承终端变量 |
| `PAPERDAY_DEBUG=1` | 仅在前台命令出错时输出详细堆栈，分享日志前请去掉本机路径 |

独立环境默认在 `~/Library/Application Support/PaperDay/runtime`。未配置独立环境的旧安装会尝试沿用兼容的文档工具。

## 代码位置

- [SwiftUI 界面](../src/Native/) 管理窗口、阅读队列和文件操作。前台与后台都通过 [launch.py](../src/launch.py) 进入本地引擎。
- [engine.py](../src/engine.py) 管理 SQLite 和定时推荐。[sources.py](../src/sources.py) 与 [model.py](../src/model.py) 处理元数据和模型选择。
- [reading.py](../src/reading.py) 管理文件与归档。[translation_skill.py](../src/translation_skill.py) 调用内置排版脚本。[reports.py](../src/reports.py) 和 [notes.py](../src/notes.py) 生成精读报告及可选笔记。

## 打包检查

运行 `/usr/bin/python3 -IB scripts/package.py`。脚本只打包[文件清单](../scripts/release-files.txt)中的源码、测试、文档与素材，检查链接、路径和常见误提交内容，输出带 SHA-256 的源码 ZIP 到 `dist/`。新增源码时请同步更新清单。

公开前请检查许可证、组件声明和截图。工作流在 macOS 检查源码包、原生逻辑和签名构建，在 Windows 检查推荐与归档、源码启动和可执行文件。主分支通过后分别保留 Windows 轻量版 ZIP 和 Mac 磁盘映像。构建不会自动发布 Release，也不调用真实模型。


## 发布验证

[跨平台构建](../.github/workflows/check.yml)先校验源码包，使用固定版本和摘要下载工具，再在临时目录调用内置程序的 `--check-documents`。自检生成双栏合成原文，模拟模型回复，实际打印中文 PDF 和精读报告，检查文字、图表、公式和证据页码。不会登录账号或调用真实模型。

仓库维护者可在 [发布工作流](../.github/workflows/release.yml) 输入同一主分支提交的成功构建编号，发布两个已经测试的包和 SHA256SUMS.txt。发布前同步 [版本号](../src/Info.plist) 与[发行说明](release.md)。普通提交不会发布或覆盖现有版本。
