# Workflow: 官方标价入库 → 用户可改 → 确认

## 核心原则（必须遵守）

1. **八仙自动获取价格的方式只有一种：厂商官方 API 标价。**
2. **不管用户实际怎么用上这个模型**（Cursor 套餐、Claude Code 网关、Codex 中转、本地代理……），先按对应**底层官方模型**的公开标价填草案。
3. **获取完成后再给用户改**：用户可改成渠道价、套餐口径或删掉；改完再确认入库。
4. **禁止**八仙自己编造 `estimated` 数字冒充有价；查不到官方价就标 `missing_price`，请用户补。
5. **禁止凭印象标 missing。** 填价前必须跑 `scripts/fetch-official-prices.py`（或等价地打开同一批官方页并按同样映射解析）。

访问通道 ≠ 计价口径的获取来源。通道只影响「怎么调用」；自动填价只认官方页。

## 何时执行

1. 资源清单确认前后（与 discover 同轮或紧随其后）
2. 每日对照官方页核价；有变更则出新草案再请用户确认
3. 用户新增模型之后
4. Better / Good 比价前，若缺已确认价格 → 先走本流程

## 步骤

### 1. 映射到底层官方模型

对 `models.json` 里每个可用模型：

1. 记下用户侧 `model_id`（如 `cursor-grok-4.6`、网关别名 `k3.1-pro`）
2. 按 `config/pricing.yaml` 的 `model_aliases` 解析官方键（如 `kimi-k3.1-pro`、`deepseek-flash`、`gpt-6.2-sol`）
3. **忽略** vendor 字段里的渠道名（`cc.nselab.net`、`crs`、Cursor 套餐等）——它们不参与自动定价
4. 解析不出：向用户确认「应对齐哪家官方哪款模型」；在用户确认前不要瞎填价

### 2. 用脚本从官方页获取标价（必须）

优先执行本 Skill 脚本：

```bash
python3 "$(dirname-of-skill)/scripts/fetch-official-prices.py" \
  --models-json "$HOME/.baxian/models.json" \
  --existing "$HOME/.baxian/pricing.json" \
  --out /tmp/baxian-pricing-draft.json \
  --table
```

脚本会：

- 先直播拉取 OpenAI / Anthropic / xAI / Google / Moonshot / DeepSeek 官方价目
- 直播没有的模型，再用 skill 自带的 `data/official_price_catalog.json`（官方价快照）兜底，来源记为 `official_fallback`
- 按别名对齐用户侧 model id
- 复用已有 `pricing.json` 里用户手工改过的 `manual` 行
- 输出草案；直播和快照都没有的才标 `missing`

规则：

- **入库与比价一律 USD / MTok**
- 非美元官方价（如智谱 CNY）抓到后按直播汇率换成 USD；保留 `original_*`、`fx_rate_to_usd`、`fx_source`
- 标准档优先（不用 Batch / Fast / Ultrafast 覆盖标准价）
- 宿主包装、中转、套餐**不参与自动定价**；最多在 notes 提醒「你的实际账单可能不同，确认前可改」
- 兜底快照仍是官方标价存档，**不是**八仙自造 estimated；读快照时同样换算成 USD
- 直播与快照都找不到：`missing_price: true`，**不要编数字**
- 若本地已有同 `model_id` 的官方价且未过期，草案可合并展示，但新增模型仍须跑脚本

### 3. 展示草案（`templates/pricing_draft.md`）

明确告诉用户：

- 下表是**官方标价初值**，与你怎么接入无关
- 若实际按渠道/套餐计费，请直接改数字
- 缺官方价的行需要你补，或允许暂时不参与比价

### 4. 用户修改 / 添加 / 删除

允许：

- 改任意单价
- 补 missing 行
- 删除不参与比价的行
- 注明套餐/渠道口径（`source_type: manual`，`user_overridden: true`）

可用可点单选推进：草案无误 → 最终确认 / 还要改。

### 5. 最终确认入库（`templates/pricing_confirm.md`）

确认后写入 `~/.baxian/pricing.json`，记录 `pricing_confirmed_at`。  
此后 Better/Good 用**用户确认后的表**做成本比较。

## 字段

```yaml
price_id: price_<model>_<YYYYMMDD>
model_id: <用户侧 id>
maps_to_official_model: <官方模型 id 或名称>
vendor: ...
currency: USD
input_per_mtok: <number|null>
output_per_mtok: <number|null>
cache_read_per_mtok: <number|null>
cache_write_per_mtok: <number|null>
context_tier: standard
source_type: official | manual   # 自动获取只用 official；用户改后用 manual
user_overridden: false
missing_price: false
source_url: https://...
verified_at: ISO-8601
notes: "官方标价初值；实际接入方式不影响自动填价"
```

## 自检

- [ ] 已跑 `fetch-official-prices.py`（或等价官方页抓取）
- [ ] 每个可用模型都尝试过官方映射与查价
- [ ] 自动写入的数字均可追溯到 `source_url`
- [ ] 没有八仙自造的假 estimated 价
- [ ] 没有把渠道别名误当成「查不到官方价」的理由
- [ ] 用户已看过草案并完成确认（或明确授权沿用）
