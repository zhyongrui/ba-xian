# 可用资源清单草案（机器级，请审阅）

下面是八仙按**本机多运行时**扫描 + 本地登记整理的草案。  
**尚未确认，不能据此正式调度。**  
请直接告诉我要：增加 / 删除 / 修改 哪些项；也可以说「按这个清单最终确认」。

## 0. 扫描覆盖

| 运行时 | 状态 | 说明 |
| --- | --- | --- |
| 当前宿主（如 Cursor 会话） | scanned / skipped |  |
| Claude Code (`claude`) | scanned / missing / auth_failed |  |
| Codex (`codex`) | scanned / missing / auth_failed |  |
| Grok CLI (`grok`/`agent`) | scanned / missing / auth_failed |  |
| 其它（用户补充） |  |  |

> 若上表几乎只有「当前宿主」，说明扫描不完整，请补充你还在用的 Agent。

## A. Agents / 运行时入口

| id | 名称 | runtime | 来源 | 状态 | 备注 |
| --- | --- | --- | --- | --- | --- |
|  |  | cursor_session / claude_code / codex / grok_cli / manual | auto / manual | known / inferred / unknown |  |

## B. Models（按运行时分组，含连通性探测）

状态说明：`known`=已测通；`failed`/`timeout`/`auth_failed`/`rate_limited`=不通或暂不可用；`inferred`/`unknown`/`skipped`=未测或无法测。

### B1. 当前宿主

| id | 来源 | 探测 | 状态 | 备注 |
| --- | --- | --- | --- | --- |
|  |  | pass/fail/skip |  |  |

### B2. Claude Code

| id | 来源 | 探测 | 状态 | 备注 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

### B3. Codex

| id | 来源 | 探测 | 状态 | 备注 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

### B4. Grok / 其它

| id | runtime | 来源 | 探测 | 状态 | 备注 |
| --- | --- | --- | --- | --- | --- |
|  |  |  |  |  |  |

### B5. 探测摘要

| 运行时 | 通 | 不通 | 限流 | 未测 |
| --- | ---: | ---: | ---: | ---: |
|  |  |  |  |  |

## C. Reasoning（按运行时）

| runtime | 档位 | 状态 | 备注 |
| --- | --- | --- | --- |
|  | low / medium / high / … |  |  |

## D. 建议 Combos（可裁剪；必须带调用通道）

| combo 建议 | runtime/agent | model | reasoning | 是否保留 |
| --- | --- | --- | --- | --- |
|  |  |  |  | 是 / 否 |

## 说明

- `known`：已能确认可调用
- `inferred`：从配置/缓存推断，请你核对
- `unknown`：还不清楚，请补充或删除
- **不要假设** Cursor 下拉框里的模型 = 你全部可用模型

改完后我会更新草案；你确认无误后，再弹出最终确认入库。
