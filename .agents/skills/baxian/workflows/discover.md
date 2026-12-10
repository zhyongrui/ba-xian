# Workflow: 发现 Agent / 模型 / 推理强度（机器级，不只当前宿主）

在还不确定用户环境里有哪些可调用 Agent、模型、推理强度时，**先探索，再给人改，最后确认入库**。  
未完成清单确认前，不得进入正式调度 / 同题竞争。

## 关键原则

**禁止只扫当前宿主。**

例如装在 Cursor 里时，不能只列出 Cursor 会话模型；必须同时扫描用户本机其它 Agent 运行时（Claude Code、Codex、Grok CLI 等）以及 `~/.baxian` 已有登记。

八仙调度的是「用户拥有的执行资源」，不是「当前窗口碰巧露出的模型下拉框」。

详见 `config/discovery_sources.yaml`。

## 目标产出

经用户确认的机器级清单：

- Agents / 运行时（cursor_session、claude_code、codex、grok_cli、手动项…）
- Models（按运行时分组）
- Reasoning efforts（按运行时分组）
- 建议 Combos（跨运行时可先给子集，再由用户裁剪）

## 步骤

### 1. 探索（Discover）— 多运行时

按下面顺序尽量并行收集，并记录「扫了谁 / 谁缺失」：

1. **当前宿主（必要但不充分）**
   - 可委派 Agent / Subagent
   - 当前会话可选模型与推理强度
2. **本机其它 Agent 运行时（必须尝试）**
   - 检测二进制是否存在：`claude`、`codex`、`grok`/`agent`、其它用户提到的 CLI
   - 读取各自配置中的模型/默认推理强度（**禁止打印 token/key**）
   - 尝试各 CLI 的 models 列表命令（失败则标 `inferred`/`unknown`）
   - 推荐直接跑本 Skill 脚本（若可执行）：
     ```bash
     bash "$(dirname-of-skill)/scripts/scan-inventory.sh"
     python3 "$(dirname-of-skill)/scripts/cast-invoke.py" scan
     ```
     或等价地按脚本逻辑手扫。Cast 扫描会标出哪些本机 CLI 可被 `workflows/cast.md` 真正调用。
3. **本地八仙库**
   - `~/.baxian/agents.json` / `models.json` / `combos.json`
4. **向用户追问遗漏**
   - 「除了上述运行时，你还有别的 Agent / 中转 / 模型入口吗？」
   - 把用户补充的项标为 `manual`

每条资源标注：

- `runtime`：属于哪个运行时
- `source`：auto / config / cli / manual
- `status`：known / inferred / unknown / failed / rate_limited / auth_failed / timeout

### 2. 连通性探测（必须测通不通）

**只扫到名字不够。** 在展示终稿前，要对候选模型做极简连通性探测。  
详见 `config/probe.yaml`。

做法：

1. 对每个「运行时 × 模型」发一次极简请求（默认提示词：`只回复OK`，超时约 45s）
2. 优先跑本 Skill 脚本（若可读）：
   ```bash
   bash "$(dirname-of-skill)/scripts/probe-models.sh" claude_code model1 model2 ...
   bash "$(dirname-of-skill)/scripts/probe-models.sh" codex model1 ...
   bash "$(dirname-of-skill)/scripts/probe-models.sh" grok_cli model1 ...
   ```
3. 当前宿主（Cursor 会话）用宿主可委派/补全接口做等价极简探测；没有接口则标明 `skipped`，并告诉用户「本宿主无法自动实测」
4. 默认串行，避免把额度打爆；连续限流则暂停该运行时后续探测并标 `rate_limited`
5. 结果写入模型条目：
   - `pass` → `status: known`，记 `probed_at`
   - `fail` / `timeout` / `auth_failed` / `rate_limited` → 对应失败状态 + 简短原因（禁止带密钥）

这是「通不通」探测，**不是**同题能力竞争，也不触发可探索性闸门里的副作用禁令（只发无害短请求）。

### 3. 整理草案并按运行时分组展示

使用 `templates/inventory_draft.md`。必须让用户看见：

- 已扫描运行时列表
- 跳过/缺失的运行时
- 各运行时下的 Agents / Models / Reasoning
- **探测结果：通 / 不通 / 限流 / 未测**
- 建议 Combos（跨运行时可先给子集，再由用户裁剪；默认建议只从 `known` 里挑）

不要把不同运行时的模型混成「当前宿主也能直接选」——若需经 Claude Code / Codex 调用，Combo 里必须带上对应 agent/runtime。

### 4. 允许用户修改 / 添加 / 删除

用户可：

- 删掉不想用的运行时、模型、强度
- 补上扫描遗漏的 Agent / 模型
- 指定某些模型只能通过某运行时调用
- 裁剪建议 Combo
- 保留探测失败的模型（须保持 `failed` 等标记，默认不进调度建议）

编辑过程可用可点单选推进（继续改 / 去最终确认）。

### 5. 最终确认并入库

`templates/inventory_confirm.md`：

- `confirm`：确认资源清单，可以据此调度
- `revise`：还要改清单

确认后写入 `~/.baxian/`，并记录：

- `inventory_confirmed_at`
- `scanned_runtimes`
- `skipped_runtimes`
- `probe_summary`（通/不通数量）
- **立刻进入价格流程**（`workflows/pricing.md`）：对**本次清单里的用户模型**跑
  `scripts/fetch-official-prices.py --models-json ~/.baxian/models.json`，
  把抓到的官方价做成草案给用户改/确认。不要用手填或凭记忆标价。
- 自检：有可用模型时，必须先跑抓价脚本再出草案；脚本后仍缺价的模型标 `missing` 并告知用户
- 自检：确认前应完成探测；若大量未测，须说明原因（限流/无接口）并征得用户同意

### 6. 何时重扫

- 用户安装了新的 CLI / Agent
- 换机器或换账号
- 调度连续报模型/Agent 不存在
- 清单里几乎只有当前宿主模型
- 用户要求「重新扫描全部 Agent」

若发现历史清单**明显只有当前宿主模型**，应主动建议重扫，不要默默沿用残缺清单。

## Combo 规则

`combo = runtime_agent + model + reasoning (+ 关键参数)`

- 必须能回答：这个 Combo 通过哪个运行时调用？
- Cursor 里的模型和 Claude Code 里的同名/不同名模型，若调用通道不同，视为不同 Combo 维度（至少 runtime 不同）
- 用户删除的项：`available=false`，保留历史但不参与新调度

## 降级

| 情况 | 做法 |
| --- | --- |
| 某 CLI 未安装 | 标记 missing，继续扫其它 |
| 某 CLI 未登录 / 列模型失败 | 保留二进制存在事实，模型标 unknown，请用户补 |
| 只拿得到当前宿主模型 | **明确警告清单不完整**，请求用户补其它 Agent，不得假装「全机扫描完成」 |
| 用户拒绝确认 | 不得调度 |

## 与「任务能力探索」的区别

| 本流程 | 任务能力探索 |
| --- | --- |
| 机器上有哪些枪、从哪条枪口开火 | 哪把枪更擅长某类任务 |
| 必须覆盖多运行时 | 在已确认清单上抽样竞争 |
