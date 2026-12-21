# Mac Local LLM Kit · Muse Glimmer 1.5 30B

在 Apple Silicon 上用 llama.cpp 和 Metal 运行 [Meta 的官方 INT4 模型](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa)。目标设备为 16 英寸 MacBook Pro，M3 Pro、36 GB 统一内存、macOS 26。推理服务只监听本机。可选的 VS Code 集成让 GitHub Copilot 规划与审查，本机 Worker 读指定文件、准备补丁并运行审核过的测试。

**给 Mac 端 Agent**　先读 [AGENTS.md](AGENTS.md)，按 [部署手册](docs/01-mac-deployment.md) 分步验收。速度、内存和最佳草稿长度要在目标机测量。

## 在 Mac 终端独立使用 OpenCode

已装好模型的用户只需要添加这个客户端。新版工具包提供专用命令 `glimmer-code`，所有项目共用一套精简规则和四个按需加载的 Skill。它直接使用现有本机 Glimmer，不重新下载权重，不修改普通 OpenCode 或 Copilot 配置。

```sh
cd "$HOME/llm-kit/kit"
git pull --ff-only
sh opencode/install.sh
sh mac/status.sh
```

如模型服务尚未启动，先在工具包目录运行 `sh mac/start.sh daily`。然后在目标项目根目录运行 `"$HOME/.local/bin/glimmer-code"`。第一次安装整个工具包时，先完成下方的「快速开始」。[安装包校验、离线安装、权限和四个 Skill 的用法](opencode/README.md)。

## 在普通 Copilot 会话里评估委派

按 [接入说明](docs/05-copilot-setup.md) 安装手动 Skill，输入 `/glimmer-eval 这批测试哪些适合本地整理？`。它只提出建议，无需启动本地模型。需要执行时再指定一项，Mac 对每次 Worker MCP 请求单独确认。已安装旧版的用户请先更新工具包、替换旧 Agent 副本并重启 MCP。参阅 [模型评测与适用范围](copilot/skills/glimmer-eval/references/evidence.md)。

## 快速开始

获准安装后，在 Mac 本机终端执行。已有项目副本时进入其根目录，跳过克隆。没有 Git 时可下载 [仓库 ZIP](https://github.com/CharlesGuooo/mac-local-llm-kit/archive/refs/heads/main.zip) 并解压。Git 和 ZIP 都只包含代码、说明和清单。

```sh
git clone https://github.com/CharlesGuooo/mac-local-llm-kit.git "$HOME/llm-kit/kit"
cd "$HOME/llm-kit/kit"
sh mac/preflight.sh
sh mac/setup.sh
sh mac/start.sh check off
sh mac/status.sh
```

安装会从 [GitHub Releases](https://github.com/CharlesGuooo/mac-local-llm-kit/releases) 取引擎和三个模型文件，逐卷验证并合卷。首次准备至少 22 GiB 可用空间。中断后重跑 `sh mac/setup.sh`。下载完成后可以断网使用本地服务，Copilot 云端会话仍需网络。

```sh
python3 tools/smoke_test.py
sh mac/stop.sh
sh mac/start.sh daily
```

基础安装和服务启停使用 macOS 系统工具。验证与校准需要 Python 3.9+，Worker 另需 Git。没有校准记录时 `daily` 关闭草稿模型。启用加速前先看 [DFlash-2](docs/03-dflash2.md)。

## 下载内容

| Release | 文件 | GiB | 1 GiB 分卷 |
|---|---|---:|---:|
| [主模型](https://github.com/CharlesGuooo/mac-local-llm-kit/releases/tag/glimmer-1.5-30b-int4) | Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf | 14.61 | 15 |
| [草稿模型](https://github.com/CharlesGuooo/mac-local-llm-kit/releases/tag/glimmer-1.5-30b-dflash2) | dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf | 1.75 | 2 |
| [视觉投影](https://github.com/CharlesGuooo/mac-local-llm-kit/releases/tag/glimmer-1.5-30b-vision) | mmproj-Muse-Glimmer-1.5-30B-INT4.gguf | 1.55 | 2 |
| [引擎](https://github.com/CharlesGuooo/mac-local-llm-kit/releases/tag/llama-b13559) | llama-b13559-bin-macos-arm64.tar.gz | 0.017 | 整包 |

三份 GGUF 共 19,234,547,392 字节，约 17.91 GiB。每个版本在 [manifests/](manifests/) 有文件大小、来源、SHA-256 和分卷顺序。模型按 [Apache 2.0](licenses/Muse-Glimmer-LICENSE.txt) 原样再分发，另附 [Meta 使用政策](licenses/Muse-Glimmer-USAGE_POLICY.md)。[上游引擎](https://github.com/ggml-org/llama.cpp/releases/tag/b13559) 保持原压缩包及 [MIT 许可](licenses/llama.cpp-MIT.txt)。旧 `engines` 仅作历史记录。

## 使用手册

1. [准备、下载、安装和离线复查](docs/01-mac-deployment.md)
2. [推理参数、API 和多模态](docs/02-llama-cpp.md)
3. [DFlash-2 工作方式与候选参数](docs/03-dflash2.md)
4. [速度、正确率、内存和校准](docs/04-benchmark.md)
5. [VS Code 和 Copilot MCP 接入](docs/05-copilot-setup.md)
6. [如何委派、审查和恢复任务](docs/06-agent-orchestration.md)
7. [Worker 参数、限制和测试命令](docs/07-worker.md)
8. [故障排查与回退](docs/08-troubleshooting.md)
9. [验收表和交接记录](docs/09-validation.md)
