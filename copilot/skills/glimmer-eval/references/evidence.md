# Glimmer 委派评测依据

证据检查于 2026-12-20。目标为 [固定版本的 Meta INT4 Q4_K](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) 和 [llama.cpp b13559](https://github.com/ggml-org/llama.cpp/releases/tag/b13559)。结论用于决定是否值得验证。尚无本项目 M3 Pro 上的真实 Java、SQL 或中文业务任务成功率。

## 哪些证据改变了判断

| 证据和条件 | 可以据此做的决定 |
|---|---|
| [WumboLabs 固定报告](https://github.com/WumboLabs/evaluations/blob/bc110302c25369ba2882ffed40390ed921e6d535/models/muse-glimmer-1.5-30b/events/muse-glimmer-1-5-30b-r9700-vulkan-ordinary/REPORT.md) 的主文件 SHA-256 与本包相同。在 AMD R9700、Vulkan、high、FP16 KV、无草稿的设置下，基础编码 5/5、进阶 3/3。另有 3 项上下文检查受预算限制。 | 可试有确定判据的小补丁。样本量小，换成 Metal 和实际代码仓库后仍要跑测试。 |
| 同一轮的[逐项结果](https://wumbolabs.dev/evaluations/muse-glimmer-1-5-30b/)记录了严格提取、过期配置导致的故障诊断、迎合错误逻辑三项失败。 | 要求给出处和反例。对“全部”“唯一根因”“证明我猜得对”保持怀疑。精确计数先用确定性工具验证。 |
| [Mac mini M5 Pro 64 GB 原始数据](https://huggingface.co/datasets/pratikgx/muse-glimmer-15-30b-m5-pro-mac-mini-bench) 中，官方 GGUF 配 DFlash-2、low、温度 0 通过 50 个小测试，含 10 个代码题、5 个工具题、5 个 32K 检索题。作者说明这组题无法区分各量化版本。 | 可尝试限定格式的小任务。这里的 32K 检索不代表多文件因果推断，也未测我们默认的 medium、温度 1。速度校准结果不提高正确性评级。 |
| [Meta 模型卡](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF#benchmarks) 在 xhigh 报 DeepSWE 74.1、Terminal-Bench 4.1 为 34.9、FrontierCode-AA 2.0 为 26.2。[方法报告](https://research.meta.ai/static/muse-glimmer-1-5-evaluation-methodology#page=4) 说明 DeepSWE 涵盖 113 个任务、91 个仓库，列出的五门语言没有 Java。终端和可合并性测试采用不同的环境、预算和判据。 | 不把三个分数平均，也不把 74.1 当成本机成功率。让本地模型整理 Java 测试线索，保留跨模块设计、故障定性和合并判断。 |
| [Artificial Analysis 独立评估](https://artificialanalysis.ai/articles/meta-muse-glimmer-1-5) 在 AA-Omniscience 上记载 21% 正确率和 51% 弃答率。[Meta 推荐参数](https://dev.meta.ai/docs/muse-glimmer/settings) 说明推理强度会影响生成长度。 | 限定依据为给定材料。最新 API、专业规则、版本差异要查一手资料。遇到缺失依赖应指出未知，不能靠提高推理强度补足。 |
| [Mac 单次工程案例](https://nusparks.fyi/posts/mac-local-models-muse-glimmer-1-5/) 使用另一种 NVFP4 转换和 Kilo。一个实现通过了它自己的 18 项测试，真实窗口仍无法推进。 | 仅作为验证设计的反例。状态机、回调和交互必须有独立集成检查，不能将此个案当作 Q4_K 的错误率。 |

## 对当前 Worker 的实际含义

本项目的 [Worker](https://github.com/CharlesGuooo/mac-local-llm-kit/blob/main/tools/worker.py) 只读取指定文件，向模型发文本，在 edit 时用临时工作树和预置命令校验。它没有论文评测里能自主探索和迭代的完整工具集。默认预算见 [Worker 配置](https://github.com/CharlesGuooo/mac-local-llm-kit/blob/main/copilot/worker.example.json)。启动 64K 服务不会改变默认 12K 输入限制。

| 当前任务 | 候选子任务 | 留给 Copilot、确定性工具或负责人 |
|---|---|---|
| Java 单测盘点 | 对同一模块少量测试标出方法、断言和异常分支，注明不确定项 | 搜索核对总数，检查继承和参数化测试，决定真实覆盖缺口 |
| 读错综的状态变化 | 给去敏样本提取事件顺序和证据位置 | 验证时钟、并发和遗漏，确定因果关系 |
| 测试脚手架或机械映射 | 按一个已审核范例生成局部补丁 | 核对字段语义、边界及预期值，确认独立测试确实执行 |
| SQL 和报表 | 基于给定定义整理表别名、连接键、过滤条件 | 核对重复行、空值、币种、舍入、写入影响和上线决策 |
| 交易幂等、访问控制、数据迁移 | 若获准，仅整理脱敏材料中的事实 | 跨服务修复、重放策略、权限、迁移执行与最终判断 |
| 小改名、格式化、已读短片段 | 通常没有 | IDE 重构、搜索或直接回答，省去委派往返 |

## 验证节省与质量

在用户另行批准的试点上，选历史已解决、允许使用且有验收答案的样本。由负责人事先写出必检条件，保留至少一个反例。对同类任务分别记录纯 Copilot 和委派两条路径，固定模型、上下文起点与完成标准。记录每个样本的遗漏、误报、回退、返工、完成时间和总消耗，失败样本也计入。出现关键误判或复核成本超过节省时，降为只读或保留给负责人。

按 [VS Code 的用量与缓存说明](https://code.visualstudio.com/docs/agents/guides/optimize-usage) 比较两个会话累计的输入、缓存命中、输出、工具结果和实际可见的 credits。净节省为基线总量减去委派路径总量。两者均应计入重试与审查。不要把 Worker 本地 token 直接等同于 Copilot 节省量，也不要把 token 差额直接换算成费用。保留汇总统计即可，避免上传原始调试日志。
