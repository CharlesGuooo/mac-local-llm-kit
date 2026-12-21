# 07　本地 Worker

Worker 运行在目标项目的根目录，使用 Git、POSIX 进程组、文件锁和 Python 3.9+ 标准库。它不需要 pip。打开经过审核的本地项目后，使用工具包中的脚本。

```sh
python3 -I "$KIT/tools/worker.py" --repo "$PROJECT" --init
```

`--init` 只创建缺失配置，同时将 `.worker/` 加入当前仓库的本地 info/exclude。旧版配置不自动覆写。已有旧别名时备份本地配置，再按 [当前模板](../copilot/worker.example.json) 合并。保护密钥文件，权限 0600。项目里的配置只包含密钥路径。

## 任务预算

| 项目 | 默认值 |
|---|---|
| 地址 / 模型 | http://127.0.0.1:8080/v1 / glimmer |
| read / edit 最大生成 | 2048 / 3072 tokens |
| 输入上限 | 12000 tokens，按引擎渲染后的真实计数 |
| 默认截止时间 / 硬上限 | 600 / 900 秒 |
| 心跳 | 客户端有 progressToken 时每 10 秒 |
| 修改行数 | 新增与删除合计最多 400 行 |

耗时包括输入处理、生成、测试和可能的一次重试。小任务优先 low 或 medium。输出遇到 length 必须当作失败。推理内容只用于同任务的后续请求，不写回复日志。`result.md`、`patch.diff` 和 `gate.log` 可能包含项目数据，留在本机并按项目保留规则处理。

## 先从命令行验证

在 [演示步骤](05-copilot-setup.md) 的同一终端执行。调试时先停止对应的 MCP 调用。

```sh
printf '解释这个函数为何无法通过单元测试。\n' > "$PROJECT/.worker/task.txt"
python3 -I "$KIT/tools/worker.py" --repo "$PROJECT" --mode read \
  --files calc.py,test_calc.py --task-file "$PROJECT/.worker/task.txt"
printf '只修改 calc.py 里的 add，使单元测试通过。\n' > "$PROJECT/.worker/task.txt"
python3 -I "$KIT/tools/worker.py" --repo "$PROJECT" --mode edit \
  --files calc.py,test_calc.py --edit-paths calc.py --gate unit \
  --task-file "$PROJECT/.worker/task.txt"
git -C "$PROJECT" apply --check "$PROJECT/.worker/last/patch.diff"
git -C "$PROJECT" diff -- calc.py
```

最后一条应无输出。临时树从 HEAD 开始，未提交的相关文件会被拒绝。提交已有改动必须遵循当前项目的流程，Agent 不应擅自提交。文件名使用仓库相对路径，禁止绝对路径、目录穿越、符号链接、受保护配置及密钥。新文件列入 edit_paths，已有文件同时列入 files。

## 测试命令

[样例](../copilot/gates.example.json) 的 unit 仅用于演示。将 `.worker/gates.json` 换成目标项目已审核的 argv 数组，使用绝对解释器或已确定的命令。不要将任意 Shell 字符串、模型输出或工具参数拼到命令中。先在相同的干净检出和无凭据环境运行一次测试，确认能发现测试且不会访问生产资源。

临时树只隔离 Git 文件变更。测试会运行修改后的代码，仍可接触当前用户有权访问的系统资源。仅使用可信项目，必要时使用单位提供的隔离环境。旧 `gate.py` 是指定上游样本的校准工具，不能直接作为业务项目的测试。

CLI 返回码依次为 0 成功、10 测试失败、11 修改失败、12 拒绝、13 超时或取消、14 模型错误。MCP 调用以返回状态和测试结果为准。
