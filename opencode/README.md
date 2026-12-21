# Glimmer 的精简 OpenCode 配置

给一台已运行 Mac Local LLM Kit 的 Apple Silicon Mac 使用。一个 OpenCode 客户端直接访问已有的 llama.cpp 服务。无需 Pi、Copilot 会话或第二份权重。只在调用 `glimmer-code` 时启用这份全局配置，普通 `opencode` 继续使用自己的配置。

## 在 Mac 上安装

先确认允许安装 OpenCode 和运行本机模型。克隆仓库后进入 `~/llm-kit/kit/opencode`。如果使用单独的 Glimmer-OpenCode-mac.zip，请先解压并进入包含本文件、`install.sh` 和 `profile/` 的目录。这个小包只含脚本和配置，仍需已有的 llama.cpp 服务与模型。

```sh
sh install.sh
```

安装脚本仅适用于原生 arm64 macOS。默认从 GitHub 下载 [OpenCode 2.6.6 官方包](https://github.com/anomalyco/opencode/releases/tag/v2.6.6)，按固定 SHA-256 核对。网络受限时，可以通过允许的渠道取得 [原始 ARM64 ZIP](https://github.com/anomalyco/opencode/releases/download/v2.6.6/opencode-darwin-arm64.zip)，运行 `sh install.sh /完整路径/opencode-darwin-arm64.zip`。遇到系统拦截按单位软件流程处理。

程序和独立状态目录位于 `~/llm-kit/opencode`，命令为 `~/.local/bin/glimmer-code`。安装不修改 shell 配置。若报 already exists，请先核对旧路径归属，不要直接覆盖。已安装同一版本时无需重装。更新时退出专用客户端，在本目录比较两份配置，按需备份和合并。保留本地自定义规则和会话数据。工具包的 git pull 不会自动更新已安装副本。

```sh
diff -ru "$HOME/llm-kit/opencode/profile" profile
diff -u "$HOME/.local/bin/glimmer-code" glimmer-code
```

## 使用

先在工具包根目录启动模型。已运行时直接检查状态。然后从**要处理的项目根目录**启动客户端。

```sh
cd "$HOME/llm-kit/kit"
sh mac/start.sh daily
sh mac/status.sh

cd /path/to/project
"$HOME/.local/bin/glimmer-code"
```

若 PATH 已包含 `~/.local/bin`，可以直接输入 `glimmer-code`。在交互窗口用自然语言描述任务，也可以按 [OpenCode 的 Skill 语法](https://opencode.ai/docs/skills/) 点名。

| 任务 | 可直接发送的示例 |
|---|---|
| [排错](profile/skills/g-debug/SKILL.md) | `@g-debug 定位这次超时的首个异常点，先复现，修改前问我。` |
| [测试先行](profile/skills/g-tdd/SKILL.md) | `@g-tdd 先用失败测试证明空列表处理错误，再做最小修复。` |
| [审查](profile/skills/g-review/SKILL.md) | `@g-review 只审查当前 diff，按严重程度列出回归风险。` |
| [交接](profile/skills/g-handoff/SKILL.md) | `@g-handoff 简述已做改动、验证结果和下一步，留在聊天中。` |

首次验收建议先在临时目录测试，避免把业务数据带入诊断。以下示例只创建一个样例文件，预期收到 `GLIMMER_OK_42`。

```sh
demo=$(mktemp -d)
printf '%s\n' GLIMMER_OK_42 > "$demo/info.txt"
(cd "$demo" && "$HOME/.local/bin/glimmer-code" run '调用读取工具读取 info.txt，只返回文件正文')
```

非交互调用不能回答权限询问，遇到需要批准的操作会拒绝。在同一示例目录打开交互界面，分别尝试修改 info.txt 和执行一条命令，点击拒绝并核对原文件未变。若没有提示，检查历史批准记录和组织策略。不要选永久允许。结束后可到工具包目录运行 `sh mac/stop.sh`。和其他客户端共用单个推理槽位，请错开大型请求。

## 配置和范围

- [全局指令](profile/AGENTS.md) 约 190 tokens，保留先澄清关键问题、最小改动、保护已有工作和验证后再交付。短技能保留原有排错、测试先行、双角度审查和交接的关键动作。审查在同一会话完成，交接默认输出文字。
- 启动器使用 [OpenCode 的独立配置和状态目录](https://opencode.ai/docs/config/) 以及独立服务进程。它不会写入原全局同步库、普通 OpenCode 或 Copilot 配置。不自动扫描项目的 OpenCode 配置，显式保留启动目录的 `AGENTS.md`。若涉及子目录，先确认适用的项目规则。依赖其他本地安全配置的仓库请先核对相应要求再启用。
- [策略](profile/opencode.json) 仅放行本机提供方和四个指定技能 ID。主模型和标题都指向 `glimmer-local/glimmer`，使用 `127.0.0.1:8080/v1`。关闭模型目录自动拉取、自动更新、插件、外部 MCP 和联网搜索。模型密钥取自已有的 `~/llm-kit/run/api.key`。不要打印环境变量。
- [权限](https://opencode.ai/docs/permissions/) 默认允许读取、搜索和加载指定技能。编辑和 Shell 默认询问。选择仅允许本次，避免保存永久批准。未经审核的命令可能访问网络或读取敏感材料。此配置不提供系统级网络隔离。OpenCode 独立 CLI 的权限和会话存储与 Copilot Worker 分开。
- [模型原生窗口](https://dev.meta.ai/docs/muse-glimmer/settings) 为 1,048,576。启动器从 `~/llm-kit/run/profile` 同步服务的窗口，check 为 32K、daily 和 deep 为 64K、long 为 128K。切换档位后重开客户端。每次输出最多 4,096 tokens，含推理。自动压缩开启，留 20% 缓冲，近期上下文保留参数设为 8,000。长日志先过滤，避免一次读取完整大文件。切换任务时用 `@g-handoff` 总结并开新会话。

## 已验证和待验证

用同一 OpenCode 2.6.6 Linux 客户端、同样的八个工具和一个合成读取任务，拦截本地模拟服务收到的请求，套用 Glimmer 官方 GGUF 聊天模板与分词器估算。原配置用现有全局提示和 19 个技能，不连接外部 MCP。精简配置只暴露四个短技能，额外隐藏 OpenCode 自带的技能目录项。

| 输入 | 原配置 | 精简配置 |
|---|---:|---:|
| 首轮 | 5,564 | 3,287 |
| 加载排错技能后的下一轮 | 8,039 | 3,497 |

不同项目的规则、工具和历史长度会影响结果。实际性能与质量需要在 Mac 上测试。建议先用无敏感数据的样本项目确认标题和主请求均走 Glimmer、技能按需加载、写入或执行会询问、拒绝后没有变更。
