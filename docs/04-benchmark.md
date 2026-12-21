# 04　性能校准与复测

先做单次测量。接通电源，保持日常 IDE 占用，暂停其它推理任务，记录芯片、系统版本、可用空间及内存压力。使用合成数据或获准样本。测试期间不要让 Copilot 与校准脚本争用服务。

```sh
sh mac/start.sh daily off
python3 tools/lbench.py once --prompt-tokens 4096 --max-tokens 512 --effort medium
python3 tools/lbench.py turns --prompt-tokens 4096 --turns 4 --max-tokens 512
python3 tools/lbench.py turns --prompt-tokens 4096 --turns 4 --edit-turn 2 --max-tokens 512
sh mac/stop.sh
```

`once` 和 `turns` 的填充长度是近似目标，以服务器报告为准。多轮测试关注 `reprocessed` 及 `cached_tokens`。追加问题通常只重算一部分，早期文件修改会减少可复用前缀。若 `finish=length`，当前输出被截断，增加预算或拆分任务。

## 自动校准

```sh
python3 tools/calibrate.py --profile daily --runs 3
sh mac/start.sh daily
sh mac/status.sh
```

脚本要求开始时端口空闲。依次启动 A 至 F，预热后执行 Python、Java、TypeScript、SQL、中文、JSON 和多轮样本。结果只保留数值和通过状态，写入 `~/llm-kit/results/`。一次校准可能持续数小时。用 Ctrl-C 中止时检查状态；脚本只停止自己启动的服务。快速试跑可用 `--runs 1`，不写入正式选择。

使用固定的短代码和确定性检查，避免执行模型生成的任意程序。短样本只能判断基本功能。需要用实际项目的预设测试再判断复杂修改质量。推测解码候选必须产生可测草稿、通过检查、具备完整测量，且多轮任务总时间的中位数至少比 A 缩短 15%。校准会排除整机 Swap 净增的轮次。基线无效或没有合适候选时选 A。若基线启动失败，脚本终止，改为手动启动 off。若其它应用引发换页，待负载稳定后复测。各档位分开保存。对长输入先用下文单独复测，再决定是否启用。

```sh
sh mac/stop.sh
python3 tools/calibrate.py --profile long --runs 3 --prompt-tokens 16384
sh mac/start.sh long
for n in 4096 16384 32768 65536; do
  python3 tools/lbench.py once --prompt-tokens "$n" --max-tokens 512 --effort low || break
done
python3 tools/lbench.py soak --minutes 30 --prompt-tokens 4096 --max-tokens 512
sh mac/stop.sh
```

测试 64K 输入需要给输出和模板留空间，所以使用 128K 服务。对照同一批量的 `long off`。遇到明显回退时显式使用 off。`deep` 若需要单独运行 `python3 tools/calibrate.py --profile deep --runs 3`。高推理强度尤其容易在短样本达到输出上限。

## 读数与验收

| 读数 | 解释 |
|---|---|
| ttft_s / visible_s | 首个增量与首个可见回答的等待时间，可能相差多个思考段 |
| prefill / decode | 每秒处理的输入和生成 token，优先使用引擎 timings |
| total_s / finish | 从发出请求到结束的时间与结束原因 |
| peak_rss_mib | 采样的服务进程驻留峰值，可能漏掉瞬时峰值及部分 Metal 分配 |
| swap_delta_mib | 整机 Swap 已用量变化，可能受其它应用影响 |
| acceptance / mean_length | 草稿接受率和每次验证的平均有效长度 |

在活动监视器的内存页同步观察整机压力。运行 `sysctl vm.swapusage` 交叉核对。比较首尾五分钟生成速度及错误数量。保留原始测量时间和测试条件，避免把不同芯片的成绩填入本机验收表。
