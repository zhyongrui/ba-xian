# 资源清单确认（可点单选）

## 何时用

已展示并（如有需要）按用户意见修改过 Agents / Models / Reasoning / Combos 草案后。

## 硬性要求

1. **调用宿主提问工具**做单选，禁止 markdown 勾选框假装可点。
2. 未确认不得写入最终活动清单，也不得开始任务调度。

## 选项

| id | label |
| --- | --- |
| `confirm` | 确认资源清单，可以据此调度 |
| `revise` | 还要改清单 |

问题文案建议：`请确认当前可用的 Agent / 模型 / 推理强度清单`

---

## AskQuestion 风格示例

```json
{
  "title": "八仙 · 资源清单确认",
  "questions": [
    {
      "id": "baxian_inventory_confirm",
      "prompt": "请确认当前可用的 Agent / 模型 / 推理强度清单",
      "allow_multiple": false,
      "options": [
        { "id": "confirm", "label": "确认资源清单，可以据此调度" },
        { "id": "revise", "label": "还要改清单" }
      ]
    }
  ]
}
```

---

## ask_user_question 风格示例

```json
{
  "questions": [
    {
      "question": "请确认当前可用的 Agent / 模型 / 推理强度清单",
      "multi_select": false,
      "options": [
        {
          "label": "确认资源清单，可以据此调度",
          "description": "写入 ~/.baxian 并进入后续调度"
        },
        {
          "label": "还要改清单",
          "description": "继续增删改 Agent / 模型 / 推理强度 / Combo"
        }
      ]
    }
  ]
}
```

---

## 纯文本回退

`当前环境没有可点击确认组件。请回复「确认清单」或「还要改」。`

## 确认后入库

- 更新 `~/.baxian/agents.json`
- 更新 `~/.baxian/models.json`
- 更新 `~/.baxian/combos.json`
- **更新 `~/.baxian/pricing.json`（见 `workflows/pricing.md`）**
- 向用户展示价格摘要；缺官方价的模型单独列出
- 记录确认时间；被删除项标记 available=false 或移出活动集
