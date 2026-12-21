# 01　Mac 安装与离线运行

## 确认环境

准备一台允许安装软件及本地模型的 Apple Silicon Mac。目标参考值为 M3 Pro 和 36 GB。关闭不需要的大型进程，接通电源。所有命令在本机终端、工具包根目录运行。建议工具包放在 `~/llm-kit/kit`。若已有不同版本，使用独立目录保留原副本。ZIP 用户解压后进入包含 README 和 mac 的目录。

```sh
pwd
sh mac/preflight.sh
df -h "$HOME"
```

核对架构为 arm64，端口 8080 空闲，磁盘有至少 22 GiB 余量。Intel 或 Rosetta 终端请换原生 Apple Silicon 环境。Python 3.9+ 和 Git 是校准与委派依赖，先检查 `xcode-select -p`，没有命令行工具时按设备允许的方式安装。基础推理可先独立验证。

下载阶段需要访问 github.com 和重定向的 release-assets.githubusercontent.com。若本机网络受限，可在获准的中转机取得完整项目和各 Release 的全部附件，通过获准渠道转移。无需在 Mac 上登录 Hugging Face 或安装包管理器。

## 安装

```sh
caffeinate -i sh mac/setup.sh
```

脚本先用 `selftest` 进行小文件合卷，再校验并解压 [b13559](https://github.com/ggml-org/llama.cpp/releases/tag/b13559)，运行版本检查。保留同目录的所有动态库和符号链接。最后取三个模型并生成本机密钥。启动时不需要访问下载站。重复安装会重新核对已完成的文件，不覆盖已有密钥。为避免系统休眠打断下载，使用系统自带 caffeinate。

| 位置 | 内容 |
|---|---|
| `~/llm-kit/llama-b13559/` | 执行文件、Metal 及推理动态库 |
| `~/llm-kit/models/` | 三个合并后的 GGUF |
| `~/llm-kit/downloads/<tag>/` | 下载中的临时文件 |
| `~/llm-kit/run/` | PID、本机密钥、当前状态及校准选择 |
| `~/llm-kit/results/` | 本机校准数据 |

只想先测试网络时运行 `sh mac/fetch.sh selftest "$HOME/llm-kit/selftest"`。脚本按仓库中的固定清单核对远程清单，再按序拼接。分卷编号从 001 开始，各部分不单独供推理使用。每合并一卷就释放对应临时文件。合卷阶段掉电可重跑，已经消耗的分卷可能要重取。

## 无网络安装

在获准的联网机器上把以下五个标签的全部附件按标签分目录存放，保留原文件名。下载每个附件时不要打开或编辑文本清单。将目录和同一提交的仓库一起转入 Mac。

```text
offline/
  selftest/
  llama-b13559/
  glimmer-1.5-30b-int4/
  glimmer-1.5-30b-dflash2/
  glimmer-1.5-30b-vision/
```

```sh
KIT_ASSETS="/Volumes/Transfer/offline" sh mac/setup.sh
```

离线源只读，临时副本仍需空间。若离线源也在同一磁盘，另留至少 18 GiB 用于存放源附件。清单和校验方式与联网安装一致。

## 独立复查和首次启动

```sh
KIT="$PWD"
for tag in glimmer-1.5-30b-int4 glimmer-1.5-30b-dflash2 glimmer-1.5-30b-vision; do
  (cd "$HOME/llm-kit/models" && shasum -a 256 -c "$KIT/manifests/$tag/SHA256SUMS") || break
done
sh mac/start.sh check off
sh mac/status.sh
python3 tools/smoke_test.py
sh mac/stop.sh
```

三个 GGUF 和随附文件均应显示 OK。服务验证通过再进行日常配置和加速测试。若系统阻止运行，保留报错和版本摘要交给设备管理员，遵循 [Apple 软件安全检查](https://support.apple.com/en-ca/102445)。不要自行清除隔离标记或关闭系统防护。
