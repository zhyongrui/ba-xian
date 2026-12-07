# 八仙 v1.1.1

- 接入智谱 BigModel 官方价目（CNY）：`glm-5.4` / `glm-5.3` / `glm-5.3-flash` 等可自动填价。
- 价格草案区分 USD / CNY，避免和美元官方价混加。

# 八仙 v1.1.0

- 定价流程会按用户清单自动拉厂商官方价；抓不到时用预制官方价快照兜底。
- 探索阶段对候选模型做连通性探测，未实测不得标为可用。
- 渠道/网关别名先映射到底层官方模型，再填价；禁止自造 estimated。

# 八仙 v1.0.4

- 增加预制官方价快照 `data/official_price_catalog.json`：直播抓取失败时作兜底，来源记为 `official_fallback`。
- 仍禁止自造 estimated；快照只存曾核实过的官方标价。

# 八仙 v1.0.3

- 新增 `scripts/fetch-official-prices.py`：直接拉取 OpenAI / Anthropic / xAI / Google / Moonshot / DeepSeek 官方价目并填草案。
- 价格流程强制先跑抓价脚本；渠道别名（网关 / Cursor）先映射到底层官方模型，禁止凭印象标 missing。
- `config/pricing.yaml` 补上 Moonshot、DeepSeek 官方来源与常用别名表。

# 八仙 v1.0.2

- 资源发现时对候选模型做连通性探测：只扫名字不够，要通过极简请求才标为可用。
- 价格入库仍以官方标价为草案，允许用户修改后再确认；查不到的标缺价，不自造估价。
- 新增 `config/probe.yaml` 与 `scripts/probe-models.sh`。

# 八仙 v1.0.1

- 每次使用时，距上次检查超过 8 小时才查询官网版本。
- 有更新时更新整个 skill 包，并显示这一版的更新说明；没有更新时，每 8 小时轮换介绍一项功能。
- 更新不会改动 `~/.baxian/` 里的能力、成本和任务记录。

# 八仙 v1.0.0

- 首个可安装版本。先问用哪种模式：不差钱、过日子或讨生活，再确认要交付什么，然后按 Agent、模型和推理强度派活。
