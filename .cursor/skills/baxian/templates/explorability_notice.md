# 可探索性说明（给用户）

## 中文模板

本任务**不适合同题多 Combo 竞争探索**。

- 原因：{reason}
- 执行方式：**单路执行**（主入口或一个 Combo 完成一次即可）
- 说明：并行探索可能争用同一外部资源、放大副作用，且学不到可靠的「谁更擅长」信号。

将按当前模式继续单路完成；失败时仍可修正/切换，但不会并行开多路做同一件有副作用的事。

## 英文模板

This task is **not suitable for same-task multi-combo exploration**.

- Reason: {reason}
- Plan: **single-path execution** only
- Note: Parallel exploration could race on the same external resource and would not yield trustworthy capability comparisons.

## 常见 reason 文案

- 涉及外部唯一资源或真实副作用（如创建远程仓库、push、发布）
- 强依赖本机/账号登录态，多路只会抢同一凭证
- 操作难回滚或不可逆（如公开仓库、删除、权限变更）
- 用户要求只做一次
- 结果几乎不可比，探索只会浪费成本

## 和「经验不足」的关系

闸门禁止探索 **不等于** 已经摸清该用谁。  
本轮只记操作可靠性，**不计入**「多 Combo 谁更擅长」的能力赛马样本。  
若你希望补经验：把任务改成可隔离、可对比的版本（例如独立 worktree），下次闸门允许时会按冷启动规则主动探索。
