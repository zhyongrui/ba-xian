# Workflow: 官方标价入库 → 用户可改 → 确认

## 核心原则（必须遵守）

1. **八仙自动获取价格的方式只有一种：厂商官方 API 标价。**
2. **不管用户实际怎么用上这个模型**（Cursor 套餐、Claude Code 网关、Codex 中转、本地代理……），先按对应**底层官方模型**的公开标价填草案。
3. **获取完成后再给用户改**：用户可改成渠道价、套餐口径或删掉；改完再确认入库。
4. **禁止**八仙自己编造 `estimated` 数字冒充有价；查不到官方价就标 `missing_price`，请用户补。

访问通道 ≠ 计价口径的获取来源。通道只影响「怎么调用」；自动填价只认官方页。

## 何时执行

1. 资源清单确认前后（与 discover 同轮或紧随其后）
2. 每日对照官方页核价；有变更则出新草案再请用户确认
3. 用户新增模型之后
4. Better / Good 比价前，若缺已确认价格 → 先走本流程

## 步骤

### 1. 映射到底层官方模型

对 `models.json` 里每个可用模型：

1. 记下用户侧 `model_id`（如 `cursor-grok-4.6`、网关别名）
2. 解析 `maps_to_official_model` / 厂商真实 ID（如 `grok-4.6`、`claude-sonnet-5-5`、`gpt-6.2-sol`）
3. 解析不出：向用户确认「应对齐哪家官方哪款模型」；在用户确认前不要瞎填价

### 2. 只从官方页获取标价

阅读 `config/pricing.yaml` 中的官方来源，打开对应厂商定价页，写入草案：

- `input_per_mtok` / `output_per_mtok`
- 缓存读写（若官方有）
- `source_type: official`
- `source_url` + `verified_at`

规则：

- 货币默认 USD
- 标准档优先；长上下文等特殊档写在 `notes` / `context_tier`
- 宿主包装、中转、套餐**不参与自动定价**；最多在 notes 提醒「你的实际账单可能不同，确认前可改」
- 官方页找不到该模型：`missing_price: true`，`source_type` 不要写成 official，**不要编数字**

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

- [ ] 每个可用模型都尝试过官方映射与查价
- [ ] 自动写入的数字均可追溯到 `source_url`
- [ ] 没有八仙自造的假 estimated 价
- [ ] 用户已看过草案并完成确认（或明确授权沿用）
