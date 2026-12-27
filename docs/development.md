# 构建与测试

面向 Apple 芯片 Mac，部署目标 macOS 14，构建需要包含 macOS 26 SDK 的 Swift 工具链。在源码根目录执行以下命令。

```sh
xcrun --sdk macosx --show-sdk-version
/usr/bin/python3 --version
./build.sh
```

脚本会编译应用及废纸篓辅助程序、生成图标、执行临时签名和校验，成功后替换构建目录里的旧版 PaperDay.app。不会安装应用、注册定时任务或下载依赖。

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

公开前请检查许可证、组件声明和截图。默认工作流只在 macOS 上验证源码包、基础测试、原生逻辑和签名构建，不执行模型调用或自动发布。
