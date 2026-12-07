# Workflow: 自动学习

## 每次任务结束必须写

1. execution 记录（combo、token、费用、耗时、尝试次数）
2. evaluation 记录（分数、硬门槛、是否通过）
3. 用户接受结果（拒绝 ⇒ 强制失败）
4. 更新 `capabilities`：按 分类 × 难度 × combo（见下方例外）
5. 追加 `task_history.json`
6. 若触发可探索性闸门：记录 `exploration_skipped` 与原因

## 禁止探索任务的学习例外

对「副作用单路任务」（push、建远程库等）：

- 可记录操作是否成功（可靠性）
- **不要**把它当作多 Combo 能力赛马样本去更新 comparative capability
- 不要因为单路成功就大幅抬高该 Combo 在「编程/写作」等类别上的竞争分

## 更新原则

- 近期加权（EMA），不要简单永久平均。
- 同类型、同难度权重更高。
- 新 Combo 不继承旧分。
- 环境故障可标 `env_failure`，慎罚能力分但仍记可靠性。
- 误分类标 `misclassified`。

## 置信

样本少 → 低置信继续探索；多样本跨难度稳定 → 才提高直接路由权重。
