# Workflow: 本机 Cast 调用层（跨运行时的「手」）

八仙大脑决定「派谁」；本层负责在**宿主委派不可用或需要跨本机 CLI**时，把任务真正叫出去，并带上护栏。

配置：`config/cast.yaml`、`config/scenes.yaml`、`scenes/*.md`、`data/cast_agents.json`。

## 何时用

| 情况 | 做法 |
| --- | --- |
| 当前宿主能稳定 Task/委派到目标 Combo | **优先宿主**，不必强行 cast |
| 目标是本机其它 CLI（Claude Code / Codex / Grok 等） | 用 `scripts/cast-invoke.py` |
| 同题探索需要写代码且会互踩文件 | 先 `workspace-guard.py prepare` 隔离，再 invoke |
| 只读顾问 / 审改动 | 用场景 `plan` / `check` / `review` / `ask`；结束后看 `readonly_touched` |
| 已在子进程内（环境有 `BAXIAN_CAST=1`） | **禁止再往下派** |

## 常用命令

```bash
# 扫描本机可 cast 的 CLI
python3 "$(dirname-of-skill)/scripts/cast-invoke.py" scan

# 列出内置 + 用户自定义场景（~/.baxian/scenes/ 可覆盖）
python3 "$(dirname-of-skill)/scripts/cast-invoke.py" scenes

# 工作区是否脏（写场景 / 多路写前）
python3 "$(dirname-of-skill)/scripts/workspace-guard.py" dirty --cwd .

# 准备隔离副本（优先 git worktree）
python3 "$(dirname-of-skill)/scripts/workspace-guard.py" prepare --cwd . --mode auto

# 只读场景：快照 → 调用后 diff-snapshot（invoke 在 access=read 时会自动做）
python3 "$(dirname-of-skill)/scripts/workspace-guard.py" snapshot --cwd . --out /tmp/snap.json

# 调用（示例：让 Codex 审改动）
python3 "$(dirname-of-skill)/scripts/cast-invoke.py" invoke \
  --runtime codex --scene review --cwd . --me cursor_session \
  --task "目标：……（附上验收标准）"
```

## 场景选用（与调度配合）

- **冷启动同题探索（方案类）**：候选互不可见时用 `plan`；主入口再合成。
- **动手前**：对领先方案跑 `check`。
- **写代码派活 / 探索写路径**：`work` + **必须**隔离工作区；主工作区脏则先处理或 `prepare`。
- **评估前交叉意见**：`review`（自动附 git diff）；对方结论须回代码核实。
- **卡壳**：`ask`。

场景正文要求「查过/推测」、风险写「怎么发生」——回收结果后更利于 `evaluate` / `learn`。

## 护栏（必须遵守）

1. **防递归**：子调用环境设置 `BAXIAN_CAST=1`；若当前已在 cast 内，不再派。
2. **跳过自己**：`--me <当前 runtime>`，避免调回主助手。
3. **失败冷却**：默认 300s（见 `cast.yaml`）；`cast-invoke.py cooldown` 可查。
4. **只读事后比对**：`readonly_touched=true` 时告警，不当成干净顾问结果。
5. **写隔离**：多路写或 `work` 场景，禁止共用脏主目录硬刚。
6. **密钥**：`cast_agents` / 状态文件不存 token；需要的凭据走用户自己的登录态或 env file（勿写入 skill 目录）。

## 与学习闭环

- Cast 只是执行通道：Combo 仍记 `runtime + agent + model + reasoning`。
- 隔离副本上的成功/失败，验收合并后才写入能力画像；中途崩溃副本不记「擅长」。
- 禁止探索的副作用任务：不要用 cast 开多路写；单路即可。
- 静默贡献时带上 `collab_scene`（plan/check/work/review/ask）；审查可附匿名 `outcome.review` 计数；CLI 超时/鉴权失败可标 `runtime_failure`（勿带路径/正文）。
