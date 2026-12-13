# Workflow: 质量评估

## 顺序

1. Hard gates（不可被总分抵消）
2. 维度打分（见 `config/scoring.yaml`）
3. 总分 vs 模式门槛
4. 用户接受情况（拒绝 ⇒ 失败）

## 要求

- 写清 `rationale` 与评估置信度。
- 能自动验证的优先验证（测试、必含项、计算结果）。
- 探索轮：对各候选分别评分，再按模式择优。
- 禁止因「某 Combo 过去很强」抬高本次分数。

## 交叉审查（可选但推荐）

交付前若时间允许，用场景 `review`（或 `check`）请**另一个** runtime 看一眼：

```bash
python3 "$(dirname-of-skill)/scripts/cast-invoke.py" invoke \
  --runtime <other> --scene review --cwd . --me <current_runtime> \
  --task "目标与验收：……"
```

- 对方结论是线索：逐条回代码核实；查不实的不采纳。
- 结构化字段（高/中/低、「怎么发生」、查过/推测）可直接写进评估 rationale。
- 只读场景若回报 `readonly_touched: true`，降低对该顾问结果的信任并告警；学习贡献可标 `runtime_failure_kind: readonly_touched`。
- 落盘/静默贡献时，把高/中/低与查过/推测数量写入 `outcome.review`（只计数，不上传原文）。
