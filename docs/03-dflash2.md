# 03　选择 DFlash-2 草稿长度

草稿模型从主模型抽取特征，提出候选，主模型批量验证。只有接受的候选足够多，节约的解码时间才能抵消额外计算。初次读取一大段代码的耗时主要受预填充影响，DFlash-2 主要优化生成。

使用与主模型同一上游版本的 `dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf`。开启时加 `-md <本机文件> --spec-type draft-dflash2 --spec-draft-ngl all`。由 `--spec-draft-n-max` 限制每轮提议数，主模型温度保持不变。16 个位置中有一个锚点，因此上限为 15。

| 候选 | 每轮最多提议 | 草稿采样 |
|---|---:|---|
| A 或 off | 0 | 不加载 |
| B | 6 | greedy |
| C | 7 | greedy |
| D | 15 | greedy |
| E | 7 | probabilistic |
| F | 15 | probabilistic |

greedy 取草稿的最高分路径。probabilistic 用请求温度采样，主模型用拒绝采样验证。主模型温度为零时不能用来代表概率方案的收益。[llama.cpp 说明](https://github.com/ggml-org/llama.cpp/blob/b13559/docs/speculative.md#dflash2-draft-dflash2) 给出 7 的示例，[Meta 指南](https://dev.meta.ai/docs/muse-glimmer/spec-decode) 推荐 15。两者都应在目标机验证。

## 手动比较

关闭其它发送请求的客户端。只在测量期间打开 `/metrics`。以下例子对同一负载分别测一次，正式决策按 [04](04-benchmark.md) 重复。

```sh
sh mac/stop.sh
GLIMMER_BENCH=1 sh mac/start.sh daily off
python3 tools/lbench.py once --prompt-tokens 4096 --max-tokens 512 --effort medium
sh mac/stop.sh
GLIMMER_BENCH=1 sh mac/start.sh daily C
python3 tools/lbench.py once --prompt-tokens 4096 --max-tokens 512 --effort medium
sh mac/stop.sh
```

确认有非零草稿提议。连续两次读取计数器，接受率等于接受数量增量除以草稿数量增量，平均每轮有效长度等于 1 加接受数量增量除以验证轮数增量。服务重启或其它客户端干扰会使增量失真。草稿未产生或计数器缺失时不要认定已加速。

## 优先看任务完成时间

1. 同一组请求分别记录第一次读取、同前缀追问和修改早期文件后的延迟。不要把缓存命中的第二轮和冷启动的第一轮比较。
2. 保持系统提示、文件排序、工具定义、推理档位和输出预算一致。让变化的任务说明放在最后。不要向真实源码中追加随机填充。
3. 生成很快却常常测试失败的候选不启用。看完整任务耗时、答案可用性、测试结果和内存压力。长上下文单独选型。
4. 随时可执行 `sh mac/stop.sh` 后以 `sh mac/start.sh daily off` 回退。修改引擎、权重或系统大版本后清除相应选择或重新校准。
