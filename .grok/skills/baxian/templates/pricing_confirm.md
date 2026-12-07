# 价格表确认（可点单选）

## 何时用

价格草案已展示，且用户完成（或声明无需）修改之后。

## 硬性要求

1. 调用宿主提问工具做单选，禁止 markdown 勾选框假装可点。
2. 未确认不得把价格表当作最终成本依据写入定稿调度逻辑。

## 选项

| id | label |
| --- | --- |
| `confirm` | 确认价格表，可以据此做成本比较 |
| `revise` | 还要改价格 |

问题文案建议：`请确认当前模型价格表（初值为官方标价，若已改过以你的为准）`

---

## AskQuestion 风格示例（中文）

```json
{
  "title": "八仙 · 价格确认",
  "questions": [
    {
      "id": "baxian_pricing_confirm",
      "prompt": "请确认当前模型价格表",
      "allow_multiple": false,
      "options": [
        { "id": "confirm", "label": "确认价格表，可以据此做成本比较" },
        { "id": "revise", "label": "还要改价格" }
      ]
    }
  ]
}
```

---

## 纯文本回退

`当前环境没有可点击确认组件。请回复「确认价格」或「还要改」。`

## 确认后

- 写入 `~/.baxian/pricing.json`
- 记录 `pricing_confirmed_at`
- 之后 Better / 过日子、Good / 讨生活 才用该表做性价比排序
