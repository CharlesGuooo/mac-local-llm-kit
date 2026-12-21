# 02　启动、切换与 API

`start.sh` 启动一个本地 llama-server 并等待健康检查。切换前先结束现有请求并执行 `sh mac/stop.sh`。只管理本工具包记录且路径相符的进程。服务在注销或重启后需手动启动。

| 命令 | 总上下文 | 默认推理强度 | 使用场景 |
|---|---:|---|---|
| `sh mac/start.sh check off` | 32768 | low | 首次启动和诊断 |
| `sh mac/start.sh daily` | 65536 | medium | 编程及问答 |
| `sh mac/start.sh deep` | 65536 | high | 多文件和疑难问题 |
| `sh mac/start.sh long` | 131072 | medium | 大量代码、长文档 |
| `sh mac/start.sh daily off vision` | 65536 | medium | 先单独验证视觉 |

第二参数默认为 `auto`，读取当前档位的校准选择。`off` 强制关闭。第三参数 `vision` 加载对应的 1.5 mmproj。视觉模式默认先关闭草稿，单测图像后可显式指定 B 至 F。在大量图片或长上下文下先观察内存，不同时启动两个服务。

## 推理设置

[llama-server 参数表](https://github.com/ggml-org/llama.cpp/blob/b13559/tools/server/README.md) 与仓库绑定。主模型用 `-ngl all -fa on -np 1 -ctk f16 -ctv f16`。Metal 共享系统内存，模型文件、上下文、运行缓冲和 IDE 都占空间。用启动日志确认实际分配和 GPU 层数。不要把磁盘文件大小当作进程峰值。

- `-b 2048 -ub 512` 分别控制逻辑批量和物理小批量。测试更小的物理批量时仅改这一项，建议先试 256。
- 默认启用单个槽位的前缀缓存和 4 个上下文检查点。`--cache-ram 0` 关闭独立的 RAM 提示词缓存池。保留滑动窗口，不加 `--swa-full`。禁用自动上下文移位，超长任务拆开处理。
- [Meta 设置](https://dev.meta.ai/docs/muse-glimmer/settings) 建议温度 1、top_p 0.95、top_k 64。显式设 min_p 0。单次请求可用 `reasoning_effort` 覆盖服务默认值。low 适合短问答，medium 适合编程，high 适合困难调试，xhigh 仅在有足够时间时使用。思考和答案共同消耗输出预算。模板不接受 none。
- 监听 `127.0.0.1:8080`，别名 `glimmer`。关闭 UI、服务器内置工具和 slots 查询。Key 保存在 `~/llm-kit/run/api.key`，仅本人可读写。钥匙不放在仓库、MCP 参数或聊天记录中。`--offline` 用于引擎加载，不能约束 IDE 或外部进程联网。

## 本机接口

```sh
sh mac/status.sh
python3 tools/smoke_test.py
python3 tools/lbench.py once --prompt-tokens 0 --effort low --ask '用中文解释数据库事务'
```

`/health` 就绪只代表服务已加载。使用 Bearer 鉴权检查 `/v1/models` 的别名。向 `/v1/chat/completions/input_tokens` 提交和聊天同样的消息结构，读取 `input_tokens`。将输入加预留输出控制在当前档位内。向 `/v1/chat/completions` 发送相同模型、消息及推理强度，读取流中 `content` 和最终 `usage`。思考增量和工具参数不能作为最终答案或可执行代码。

## 图片和视频

```sh
sh mac/stop.sh
sh mac/start.sh daily off vision
python3 tools/smoke_test.py --image
```

图片测试在内存中生成纯色 PNG，通过 data URI 发送。再用无敏感信息的横向截图核对表格数值、标签与布局。每图最多 4096 视觉 token。PDF 先按授权在本机渲染所需页面。

视频需要另外提供已获准的 `ffmpeg` 与 `ffprobe`，检查 `command -v ffmpeg` 和 `command -v ffprobe`。引擎包不含两者。在本地用两段颜色不同的短片合成测试，核对先后顺序。使用本机兼容客户端发送内嵌 video_url 数据，不能用云端视频地址代替离线测试。缺解码器或客户端不支持时，改用抽帧图片并标记原生视频未验收。[官方运行指南](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B/blob/main/GETTING_STARTED.md)
