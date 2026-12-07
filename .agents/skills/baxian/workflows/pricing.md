# Workflow: 模型价格草案 → 用户修改 → 确认入库

清单里出现的每个 model，都应在 `~/.baxian/pricing.json` 有对应价格记录。  
**只扫模型却不写价格 = 流程未完成。**  
价格和 Agent/模型清单一样：**先探索出草案，允许用户增删改，再最终确认。**

## 何时执行

1. 资源清单探索 / 确认入库时（与 discover 同轮或紧随其后）
2. 每日核价（`update_policy: daily`）后若有变更，再给用户确认
3. 用户新增模型之后
4. Better / Good 要做成本比较之前，若价格缺失或未确认 → 先走本流程

## 步骤（与模型探索同构）

### 1. 探索出价格草案

1. 读取当前 `models.json` 中 `available: true` 的模型
2. 优先查厂商**官方 API 定价页**，填入草案
3. 查不到：标 `estimated` 或 `missing_price`，不要瞎填成 official
4. Cursor / 宿主包装名尽量映射到底层官方模型，并在 notes 说明「宿主计费可能另算」
5. **禁止打印 API Key**

### 2. 展示草案给用户

用 `templates/pricing_draft.md` 展示表格，至少包含：

- model_id
- 输入 / 输出（USD / 1M tokens）
- 缓存读写（若有）
- source_type：official / estimated / manual / missing
- source_url
- verified_at
- notes

必须明确告诉用户：

- 这是草案，尚未定稿
- 可以改任何数字、改来源、删掉不适用的价、补上中转/渠道价
- 官方价只是默认参考，**以你确认的为准**

### 3. 允许用户修改 / 添加 / 删除

用户可以：

- 改 input/output/cache 单价
- 把 official 改成自己的渠道价（`source_type: manual`）
- 删除不想参与比价的模型价格行
- 为缺价模型手工补价
- 注明「按 Cursor 套餐不计 API 价」等特殊规则（写入 notes，调度时遵守）

改完后更新草案再展示；可多轮。

推进时优先用宿主**可点单选**：

- 价格草案无误，进入最终确认
- 我还要改价格

### 4. 最终确认并入库

用 `templates/pricing_confirm.md` 可点单选：

- `confirm`：确认价格表，可以据此做成本比较
- `revise`：还要改价格

仅当确认后：

1. 写入 `~/.baxian/pricing.json`
2. 记录 `pricing_confirmed_at`
3. Better/Good 才允许用该表做性价比排序

未确认前：可以展示预估，但不得把未确认价格当成已定成本真相。

## 规则

1. 货币默认 **USD**（用户可要求改展示，存储仍建议保留 USD 字段）
2. 优先官方价作**初值**，不是不可修改的终值
3. 用户改过的价：`source_type: manual`（或保留 official 并加 `user_overridden: true`）
4. **禁止**在用户没改的情况下把 estimated 标成 official
5. 中转/第三方渠道价：允许用户写入；若用户声明「调度用渠道价」，记下 `pricing_preference: channel|official`
6. 缺价模型：可暂时 `missing_price: true`，但 Better/Good 默认不要拿它当「最便宜赢家」

## 官方来源（初值参考）

| 厂商 | 来源 |
| --- | --- |
| OpenAI | https://developers.openai.com/api/docs/pricing |
| Anthropic | https://platform.claude.com/docs/en/about-claude/pricing |
| xAI / Grok | https://docs.grok.com/developers/pricing |
| Google | https://ai.google.dev/gemini-api/docs/pricing |
| 其它 | 该厂商官方 docs 定价页 |

## 写入字段

```yaml
price_id: price_<model>_<YYYYMMDD>
model_id: <与 models.json 一致或可映射>
vendor: ...
currency: USD
input_per_mtok: <number|null>
output_per_mtok: <number|null>
cache_read_per_mtok: <number|null>
cache_write_per_mtok: <number|null>
context_tier: standard
source_type: official | estimated | manual
user_overridden: false
source_url: https://...
verified_at: ISO-8601
missing_price: false
notes: ""
```

## 确认前检查

- [ ] 每个可用模型都有价格行，或明确 missing 且用户已知晓
- [ ] 用户改过的数字已反映在草案中
- [ ] 已完成可点（或等价）最终确认
