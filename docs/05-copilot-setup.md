# 05　连接本机 VS Code 与 GitHub Copilot

在本机 VS Code 窗口使用已获准的 GitHub Copilot 模型。由它调用 stdio MCP 工具。无需添加 Glimmer 到模型选择器，也不要为此启用 BYOK。SSH、容器、远程开发和云端编码代理中的 localhost 属于各自运行环境，这份配置只针对同一台 Mac。

## 先确认数据范围

检查组织允许 [MCP 服务器](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-mcp-usage/configure-enterprise-allowlist)、当前工作区可信、命令行工具可用。不要为加载工具而信任未知工作区。被禁用时停止接入并联系管理员。Copilot 能够接收编辑器上下文、指令、路径、工具回执和主动打开的补丁。即使推理在本地，也只处理允许进入该会话的信息。仅限本机处理的数据请使用获准的独立本地工作流。

## 先安装仅提供建议的 Skill

在 Mac 进入最新版工具包，按 [VS Code 的手动触发规则](https://code.visualstudio.com/docs/agent-customization/agent-skills) 安装整个 [glimmer-eval](../copilot/skills/glimmer-eval/SKILL.md) 目录。个人安装可在多个项目复用；只给一个项目使用时，将目标目录改为该项目的 `.github/skills`。同一用户只保留一份生效副本。

```sh
cd "$HOME/llm-kit/kit"
git pull --ff-only
dest="$HOME/.copilot/skills"
mkdir -p "$dest"
if [ -e "$dest/glimmer-eval" ]; then
  diff -ru "$dest/glimmer-eval" copilot/skills/glimmer-eval
else
  cp -R copilot/skills/glimmer-eval "$dest/"
fi
```

ZIP 用户使用新解压的目录并跳过 git pull。已存在时上述命令只显示差异，先保留自定义内容，再更新副本。若已复制过旧的 Glimmer Orchestrator，也要更新原位置的同名文件或停用旧副本。原 Worker 进程需停止并重启才能使用弹窗版本。确认 MCP 参数指向这份新版工具包。

在普通 Copilot Agent 的新会话里输入 `/`，选择 `glimmer-eval`。找不到时，检查 Chat 的 Customizations → Skills 和组织权限。保持模型服务关闭也能试验。输入 `/glimmer-eval 我有 60 份尚未读入的 Java 测试，如何梳理超时覆盖？` 后只应看到建议，不能出现 Worker 工具调用或确认弹窗。这一步不需要安装 MCP 或启动 llama.cpp。

希望 Copilot 偶尔主动提醒时，给普通会话一条说明即可。

> 遇到大量尚未读入、可核验的重复工作，可以提醒我使用 /glimmer-eval。只有我亲自输入该命令才评估。只在我明确把某一项交给 Glimmer 后调用一次 run_local_task。拒绝后不要重试，不要用终端或其他接口代替。

Skill 的 `disable-model-invocation: true` 约束 Skill 自动加载，不能单独管住其他工具。如果只需要建议，保持 Glimmer 的 MCP 服务禁用。需要实际委派时再完成下文。

## 用隔离样例验证执行能力

先启动 `sh mac/start.sh daily`。第一次请在工具包根目录开新终端创建无敏感内容的临时仓库。这些命令只在新目录做一次本地提交。

```sh
KIT="$PWD"
PROJECT=$(mktemp -d "$HOME/glimmer-demo.XXXXXX")
git -C "$PROJECT" init -q
printf 'def add(a, b):\n    return a - b\n' > "$PROJECT/calc.py"
printf 'import unittest\nfrom calc import add\nclass TestAdd(unittest.TestCase):\n    def test_add(self): self.assertEqual(add(2, 3), 5)\n' > "$PROJECT/test_calc.py"
git -C "$PROJECT" add calc.py test_calc.py
git -C "$PROJECT" -c user.name=Demo -c user.email=demo@example.invalid commit -qm fixture
python3 -I tools/worker.py --repo "$PROJECT" --init
printf 'KIT=%s\nPROJECT=%s\n' "$KIT" "$PROJECT"
command -v python3
```

检查 `.worker/config.json` 和 `.worker/gates.json`。样例 unit 使用 Python unittest。可先按 [Worker 单测步骤](07-worker.md) 独立跑通，再在 VS Code 打开 PROJECT 本身。

## 注册服务与自定义 Agent

1. 复制 [MCP 模板](../copilot/mcp.example.json) 的 glimmer 条目到 PROJECT 根目录 `.mcp.json` 的 `mcpServers` 中。若已有同名服务则先人工比较。将三个占位符换成上面打印的绝对路径。保留 `-I`，不要写入 API Key。每个工作区显式绑定一个项目根，避免全局配置误读其它仓库。
2. 普通 Agent 可直接使用启用的工具。如需固定职责，选装 [编排 Agent](../copilot/Glimmer-Orchestrator.agent.md) 到 `~/.copilot/agents/`，或经项目许可放到 `.github/agents/`。本地新增配置应排除出 Git 提交；已跟踪文件按项目流程合并。
3. 选择 Copilot harness，打开 Chat 的定制界面检查 MCP Servers 和 Tools。确认 glimmer 仅暴露 run_local_task。选 [Manual permissions](https://code.visualstudio.com/docs/agents/run/approvals)，核对已保存的批准规则，按次选 Allow Once。VS Code 的审批与本机 Worker 的弹窗相互独立。
4. 分开做三次调用。先发送“同意让 Glimmer 只读 calc.py 和 test_calc.py，概括错误原因”，在 Mac 弹窗选拒绝，检查没有新模型请求和回执覆盖。第二次由用户重新授权并仅允许本次，核对真实工具记录和 `.worker/last/block.txt`。第三次另发“同意 Glimmer 只修改 calc.py 修复加法，使用 unit，不要应用补丁”，确认本次 edit 弹窗，再查 `gate`、`diffstat` 和本地补丁。原始 calc.py 应保持不变。
5. 成功后才在目标业务仓库执行 `--init`，单独配置绝对路径和已审核的测试。不要将示例仓库目录传给业务会话。

[新版配置](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) 使用根目录 `.mcp.json`，用户级路径是 `~/.copilot/mcp-config.json`。旧 Local harness 才使用 [兼容模板](../copilot/mcp.legacy.example.json) 和 `.vscode/mcp.json` 的 `servers` 字段。只注册一份，避免重复调用。旧版工具名以界面提供的名称为准。

## 可选的本地诊断

仅在合成样例项目排查多轮重算时，从工具包目录执行下列命令。它只转发本地 Worker 到模型的流量，不会显示 Copilot 云端费用。

```sh
python3 -I tools/copilot_tap.py --listen 127.0.0.1:8081 --upstream http://127.0.0.1:8080 --log "$HOME/llm-kit/run/tap.jsonl"
```

把样例项目 `.worker/config.json` 中的 base_url 临时改为 `http://127.0.0.1:8081/v1`，连续两次委派相同文件。恢复 8080 后用 Ctrl-C 停止诊断，执行 `python3 -I tools/copilot_tap.py report "$HOME/llm-kit/run/tap.jsonl"`。日志记录请求长度、哈希和响应统计。字符换算列仅供趋势参考，实际 token 预算以引擎接口为准。

## 连接故障

- 无调用时先查 MCP 输出、工具列表、工作区信任和组织限制。确认 VS Code 可执行指定 Python，模型端口和别名正确。自定义 Agent 只负责指导，权限最终由客户端和 Worker 约束。
- [Copilot CLI 参考](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) 的工具默认超时为 30000 毫秒。模板设置 960000 毫秒，Worker 有自己的截止时间。用一次超过 30 秒的测试验证当前 VS Code 宿主行为。若客户端不支持该字段，按当前宿主规则缩短任务。断开后先查看本地回执，避免重复执行。
- 禁用时先在 VS Code 停止 glimmer MCP，移除自己添加的条目和 Agent，再停本地服务。保留用户其他配置。
