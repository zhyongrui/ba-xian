# 八仙（baxian）

多 Agent 智能调度 Skill：通过多轮同题竞争探索「Agent + 模型 + 推理强度」组合能力，并按 **不差钱 / 过日子 / 讨生活** 三种模式调度任务。

## 安装（Grok Build）

本仓库开发目录：`baxian/`。

安装到本机用户技能目录（Agents Window + Terminal UI 均可发现）：

```bash
# 已由安装脚本同步到：
# ~/.agents/skills/baxian
# ~/.cursor/skills/baxian
# ~/.grok/skills/baxian
```

项目内也可放在：

- `.cursor/skills/baxian`
- `.agents/skills/baxian`
- `.grok/skills/baxian`

运行时能力数据默认写在：`~/.baxian/`（与 Skill 文件分离，避免更新 Skill 丢历史）。

## 使用

在 Grok Build 对话中：

- 直接说「用八仙来调度」或 `/baxian`
- 或提到多 Agent 调度、不差钱/过日子/讨生活等触发词

新任务会先让你选模式，再确认 Task Contract，然后探索或路由执行。

## 目录

- `SKILL.md` — 主调度规则
- `config/` — 阈值
- `workflows/` — 分阶段手册
- `templates/` — 对外模板
- `data/` — 种子数据（空模板）
- `references/` — 设计摘要
