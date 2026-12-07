# 模式单选（必须用宿主提问工具）

## 硬性要求

1. **第一条动作 = 调用宿主提问工具**，弹出可点击 radio / choice。
2. **禁止**把 `○` / markdown 列表直接发给用户冒充可点单选。
3. 只有确认当前会话**没有**任何 ask/choice/question 类工具时，才用「纯文本回退」。
4. 跨平台 ≠ 不用原生能力：有工具就用；没有再降级。
5. **按用户对话语言显示选项文案**（见下方「本地化」）。

八仙是跨平台 Skill：不要写死只支持某一家；按当前宿主实际工具名与参数 schema 调用。

---

## 本地化（很重要）

| 用户对话语言 | 选项如何显示 |
| --- | --- |
| 中文（默认若用户一直在说中文） | **只显示中文名**：不差钱 / 过日子 / 讨生活，不要带 Best/Better/Good |
| 英文 | 只显示英文：Best / Better / Good（可用短中文意译作 description，可选） |
| 其他语言 | 优先跟用户语言；内部 id 仍用 `best` / `better` / `good` |

内部模式 id 永远是：`best` | `better` | `good`。  
对外 label 跟用户语言走。

---

## 选项语义

### 中文对话（推荐默认）

| id | label | description |
| --- | --- | --- |
| `best` | `不差钱` | `质量优先，可多 Combo 竞争。门槛 90` |
| `better` | `过日子（默认）` | `达标前提下选性价比最高。门槛 80` |
| `good` | `讨生活` | `最低成本合格即可。门槛 60` |

问题文案：`这次任务，你想怎么完成？`  
默认：`better`

### 英文对话

| id | label | description |
| --- | --- | --- |
| `best` | `Best` | `Quality first; multiple combos may compete. Floor 90` |
| `better` | `Better (default)` | `Best value among options that meet the bar. Floor 80` |
| `good` | `Good` | `Lowest cost that still passes. Floor 60` |

Prompt: `How should we run this task?`  
Default: `better`

---

## 宿主 A：AskQuestion 风格（中文示例）

```json
{
  "title": "八仙 · 模式选择",
  "questions": [
    {
      "id": "baxian_mode",
      "prompt": "这次任务，你想怎么完成？",
      "allow_multiple": false,
      "options": [
        { "id": "best", "label": "不差钱 — 质量优先，可多 Combo 竞争。门槛 90" },
        { "id": "better", "label": "过日子（默认）— 达标前提下选性价比最高。门槛 80" },
        { "id": "good", "label": "讨生活 — 最低成本合格即可。门槛 60" }
      ]
    }
  ]
}
```

---

## 宿主 B：ask_user_question 风格（中文示例）

```json
{
  "questions": [
    {
      "question": "这次任务，你想怎么完成？",
      "multi_select": false,
      "options": [
        { "label": "不差钱", "description": "质量优先，可多 Combo 竞争。门槛 90" },
        { "label": "过日子（默认）", "description": "达标前提下选性价比最高。门槛 80" },
        { "label": "讨生活", "description": "最低成本合格即可。门槛 60" }
      ]
    }
  ]
}
```

---

## 纯文本回退（中文）

`当前环境没有可点击的单选组件，请直接回复 1 / 2 / 3。`

```text
这次任务，你想怎么完成？请回复序号：

1. 不差钱 — 质量优先，可多 Combo 竞争。门槛 90
2. 过日子（默认）— 达标前提下选性价比最高。门槛 80
3. 讨生活 — 最低成本合格即可。门槛 60

不选则用过日子。
```
