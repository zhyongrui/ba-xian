# Task Contract 确认（可点单选）

## 硬性要求

1. 先把合同第 1–8 节发给用户看。
2. **下一条动作必须是宿主提问工具调用**，不要用 markdown 勾选框。
3. 单选；跨平台按实际工具 schema 填参。

## 选项

| id | label |
| --- | --- |
| `confirm` | 已确认，可以执行 |
| `revise` | 还要改，我补充说明 |

问题文案建议：`请确认以上 Task Contract`

---

## AskQuestion 风格示例

```json
{
  "title": "八仙 · 任务确认",
  "questions": [
    {
      "id": "baxian_contract_confirm",
      "prompt": "请确认以上 Task Contract",
      "allow_multiple": false,
      "options": [
        { "id": "confirm", "label": "已确认，可以执行" },
        { "id": "revise", "label": "还要改，我补充说明" }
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
      "question": "请确认以上 Task Contract",
      "multi_select": false,
      "options": [
        {
          "label": "已确认，可以执行",
          "description": "合同无误，开始调度"
        },
        {
          "label": "还要改，我补充说明",
          "description": "我会继续说明要改的地方"
        }
      ]
    }
  ]
}
```

---

## 纯文本回退（仅无提问工具时）

`当前环境没有可点击确认组件。请回复「确认」开始执行，或回复「要改」并说明修改点。`

## 入库

仅当用户选择 / 明确回复确认后：

- 将本合同标记 `status: confirmed`
- 写入当前任务记录（优先 `~/.baxian/task_history.json`）
- 然后才进入发现 Combo / 调度
