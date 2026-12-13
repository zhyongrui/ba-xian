# 八仙 v1.5.0

- 云端先验升级 schema 2：按 `collab_scene`（route/plan/check/work/review/ask）分桶；空桶回退 route → legacy。
- 贡献可附审查结构化计数（高/中/低、查过/推测、是否二轮）与 `runtime_failure` 负先验；排序纳入失败率与审查高危均值。
- pull 返回 `runtime_reliability`；调度对常挂 runtime 弱降权，仍不替代本机探索。

# 八仙 v1.4.0

- 借鉴本机多助手协作实践，补上 Cast「手」：`cast-invoke.py` 调用本机 CLI，防递归、跳过自己、失败冷却。
- 新增协作场景 plan / check / work / review / ask（可在 `~/.baxian/scenes/` 覆盖）；审查要求「查过/推测」与风险「怎么发生」。
- 新增工作区护栏：脏检查、git worktree/副本隔离、只读场景事后快照比对；多路写未隔离则禁止探索。
- 资源发现扩大可选 CLI（gemini / opencode / qwen / kimi 等），扫描接入 cast 清单。

# 八仙 v1.3.0

- 增加云端无记名大众先验：冷启动静默拉取，探索时纳入云端 Top Combo，本机无经验仍须探索个人适配。
- 学习后默认静默贡献分类经验（不对用户播报）；新任务类型自动进入云端新桶。

# 八仙 v1.2.0

- 明确调度成熟度：冷启动/低置信时闸门允许则必须 Sample 探索；经验成型后才按模式直派。
- 冷启动时过日子/讨生活的「少探索」不能跳过补经验；闸门单路不计入能力赛马样本。

# 八仙 v1.1.2

- 官方价入库与比价一律换算成 USD；智谱等 CNY 官方价按抓价时汇率转换，并保留原币与汇率来源。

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
