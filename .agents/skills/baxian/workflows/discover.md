# Workflow: 发现 Agent / 模型 / 推理强度，并与用户确认清单

在还不确定用户环境里有哪些可调用 Agent、哪些模型、哪些推理强度时，**先探索，再给人改，最后确认入库**。  
未完成清单确认前，不得进入正式调度 / 同题竞争。

## 目标产出

一份经用户确认的执行资源清单：

- Agents（可委派目标）
- Models（可用模型）
- Reasoning efforts（可用推理强度档位）
- 由此生成的候选 Combos（可先生成建议集，再由用户裁剪）

## 步骤

### 1. 探索（Discover）

并行尽量收集：

1. **自动发现**（宿主能力允许时）
   - 可委派 Agent / Subagent / 团队成员列表
   - 可用模型列表
   - 可设置的推理强度 / effort 档位
   - 其他会实质影响结果的关键参数档位
2. **读取本地登记**
   - `~/.baxian/agents.json`
   - `~/.baxian/models.json`
   - `~/.baxian/combos.json`
3. **标注不确定项**
   - `known`：已验证可调用
   - `inferred`：从文档/UI/历史推断，未实测
   - `unknown`：尚不清楚，需用户补充

宿主什么都给不了时：明确说明「当前无法自动枚举」，进入纯手动建档，而不是假装已经发现。

### 2. 整理草案并展示给用户

用清晰表格/清单展示草案（见 `templates/inventory_draft.md`），至少包含：

| 类别 | 字段示例 |
| --- | --- |
| Agent | id / 名称 / 来源(auto\|manual) / 状态(known\|inferred\|unknown) / 备注 |
| Model | id / 厂商 / 来源 / 状态 / 备注 |
| Reasoning | 档位名（如 low/medium/high/xhigh） / 是否确认可用 |
| 建议 Combo | agent + model + reasoning 的候选组合（可先给合理子集，不必笛卡尔积全展开） |

必须告诉用户：

- 哪些是自动发现的
- 哪些只是猜测
- 哪些还空着，需要他们补

### 3. 允许用户修改 / 添加 / 删除

明确邀请用户编辑清单，例如：

- 删除不可用或不想用的 Agent / 模型 / 强度
- 添加自动发现遗漏的项
- 改名、合并重复项、标记禁用
- 增删建议 Combo，或指定「这些组合禁止参与探索」

可用一轮或多轮对话完成编辑；每轮改完后更新草案再展示。

涉及「是否采用当前草案继续」的选择时，优先用宿主**可点单选**（同模式选择规则），例如：

- 清单无误，进入最终确认
- 我还要改，继续补充

禁止只用 markdown 勾选框假装可点。

### 4. 最终确认并入库

用户表示清单 OK 后，再做一次最终确认单选（`templates/inventory_confirm.md`）：

- `confirm`：确认资源清单，可以据此调度
- `revise`：还要改

仅当确认后：

1. 写入 / 更新 `~/.baxian/agents.json`
2. 写入 / 更新 `~/.baxian/models.json`
3. 生成或更新 `~/.baxian/combos.json`
4. 记录 `inventory_confirmed_at` 与来源说明
5. 才允许进入后续「任务能力探索 / 路由调度」

### 5. 之后何时要重新走本流程

出现以下情况应重新探索并再次确认（可做增量确认，不必从头空谈）：

- 用户更换宿主 / 账号 / 工作区
- 用户说有新 Agent 或新模型
- 调度时连续出现「模型不存在 / Agent 不可用」
- 本地清单为空，或大量条目仍是 `unknown`/`inferred`
- 用户显式要求「重新扫描可用资源」

## Combo 规则

`combo = agent + model + reasoning_effort (+ 关键参数)`

- 任一实质变化 → 新 `combo_id`，不继承旧分
- 来源：`auto_discovered` / `manual` / `user_confirmed`
- `available=false` 不参与抽样
- 用户删除的项：标记不可用或移出活动清单，保留历史能力数据（如有）供审计，但不参与新调度

## 降级

| 情况 | 做法 |
| --- | --- |
| 无法列 Agent | 请用户手动添加；或退化为「当前主入口自身」一个 agent |
| 无法列模型 | 请用户手动提供模型 id 列表 |
| 无法设推理强度 | Combo 退化为 agent+model，并标注 reasoning=uncontrolled |
| 用户拒绝确认 | 不得调度；停留在清单编辑 |

## 与「任务能力探索」的区别

| 本流程（资源清单探索） | 任务能力探索（dispatch） |
| --- | --- |
| 弄清环境里有谁、有什么模型/强度 | 弄清谁更擅长某类任务 |
| 先做，且需用户确认清单 | 清单确认后才能做 |
| 结果写入 agents/models/combos | 结果写入 capabilities/task_history |
