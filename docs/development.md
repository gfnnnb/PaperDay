# 构建与测试

## Windows 轻量版

[本机服务](../windows/server.py) 只绑定回环地址，静态文件使用白名单。API 需要本次启动的令牌和同源请求。网页只开放推荐、链接导入和书库操作。两端共用推荐和归档逻辑，文件锁与可执行文件查找见 [platform_io.py](../src/platform_io.py)。

使用 Python 3.11+，在仓库根目录执行以下命令。测试使用隔离的临时书库和模拟模型。最后一条命令会启动交互版。

```powershell
python -X utf8 -IB tests/test_platform.py
python -X utf8 -IB tests/test_windows.py
python -X utf8 -IB tests/smoke_windows.py PaperDay.cmd
.\PaperDay.cmd
```

[Windows 构建步骤](../.github/workflows/check.yml) 使用 Python 3.12 x64 和 PyInstaller。编译后用 `python -X utf8 -IB tests/smoke_windows.py dist/PaperDay.exe` 验证应用、静态文件及空书库。该测试不连接真实用户的 Codex 账号。

## macOS 原生版

面向 Apple 芯片 Mac，部署目标 macOS 14，构建需要包含 macOS 26 SDK 的 Swift 工具链。在源码根目录执行以下命令。

```sh
xcrun --sdk macosx --show-sdk-version
/usr/bin/python3 --version
./build.sh
```

脚本会编译应用及废纸篓辅助程序、生成图标、执行临时签名和校验，成功后替换构建目录里的旧版 PaperDay.app。不会安装应用、注册定时任务或下载依赖。

## 构建 macOS 发行包

在 Apple 芯片 Mac 上创建干净的 Python 3.12 环境后运行以下命令。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install pyinstaller==6.16.0
PYTHON="$PWD/.venv/bin/python" ./scripts/macos-dmg.sh
```

脚本将基础引擎打包为 `Contents/Helpers/PaperDayCore`，签名后在临时空书库运行同步检查，再创建并校验 `dist/PaperDay-macOS-arm64.dmg`。文档任务仍优先使用已安装的可选运行环境。构建不会修改本机已安装的应用或注册后台任务。

## 文档工具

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
