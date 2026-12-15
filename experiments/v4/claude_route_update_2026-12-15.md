# V4 模型替换与生成预算

2026-12-15，按研究者决定在付费预实验前用 `claude-opus-4-8` 替换不可用的 Gemini 路线。新协议 ID 为 `article_ex_v4_protocol_v1_r1_claude`。Claude 占原模型槽位，替换其任务 ID 中的模型名。两项研究的提示文字、任务顺序、学科、任务数、随机种子、Study 2 材料与抽样顺序均经对照核实。历史 Gemini 数据和 12 月 13 日实施快照仍可查阅。

## 模型选择

`claude-opus-4-8` 在用户提供的 Token 秘密花园截图显示 76.92%，是当时截图中最高的 Claude 状态读数，展示价为每百万输入 ¥8.40、输出 ¥42.00。Sonnet 5.5 价格较低，截图状态为 42.31%，仅查询模型目录就收到了应用层错误。Opus 5.5 为 70.68%，且每次运行自适应思考。Opus 4.8 官方接口省略 `thinking` 时关闭扩展推理，适合沿用本实验的低推理开销设定。截图状态读数的计算口径和采样窗口未知。该读数只能用于选取预实验候选。Anthropic 将 Opus 4.8 列为仍可用的旧版，官方最早退役日期为 2027-05-28。[Opus 4.8 官方说明](https://platform.claude.com/docs/en/models/opus-4-8/overview) · [思考模式差异](https://platform.claude.com/docs/en/models/opus-5-5/migration-guide#handle-thinking-in-every-response)

| 模型请求 ID | 渠道 | 请求设置 | 每百万输入 / 输出 tokens |
| --- | --- | --- | --- |
| `gpt-5.6-terra` | mmh1 中转 Chat Completions | `reasoning_effort=none` | CNY 1.30 / 7.80 |
| `claude-opus-4-8` | mmh1 中转 Anthropic Messages | 省略 `thinking` | CNY 8.40 / 42.00 |
| `deepseek-flash` | DeepSeek 官方 | `thinking.type=disabled` | USD 0.30 / 1.20 |
| `qwen3.8-flash` | 阿里云百炼北京工作空间 | `enable_thinking=false` | CNY 0.80 / 2.70 |

GPT 沿用 10 月中转标价，当前价待核实。Claude 使用本次截图标价。DeepSeek 使用官方高峰、未缓存输入价，当前官方文档将该请求 ID 对应到 V4.1-Flash-1214。Qwen 使用北京官方原价。两项研究共用同一套模型路线，输出上限 4,096 tokens，客户端 180 秒，无工具和自动重试。[DeepSeek 官方价格](https://api-docs.deepseek.com/quick_start/pricing/) · [Qwen 北京价格](https://help.aliyun.com/zh/model-studio/qwen3-8-flash)

## 生成费用估算

按每次 2,048 输入及 4,096 输出 tokens 的预留口径。各币种各自计算，未折算汇率。Study 2 只要求输出一个候选编号，若正常返回短 JSON，预计实际生成用量将低于按输出上限预留。

| 阶段 | 请求数 | 人民币估算 | 美元估算 |
| --- | ---: | ---: | ---: |
| Study 1 技术预实验 | 16 | ¥0.946176 | $0.022119 |
| Study 1 正式 | 120 | ¥7.096320 | $0.165888 |
| Study 2 技术预实验 | 16 | ¥0.946176 | $0.022119 |
| Study 2 正式 | 320 | ¥18.923520 | $0.442368 |
| 仅两项正式实验 | 440 | ¥26.019840 | $0.608256 |
| 含两项技术预实验 | 472 | ¥27.912192 | $0.652494 |

最后一行加总各阶段账本的六位小数向上取整金额。人民币估算中约 ¥22.33 来自 Claude。缓存不按折扣计入预算。中转倍率、缓存附加费、失败扣费及真实账单待核实。表内金额用于本地预留。

## 运行状态

四个精确 ID 都通过现有账户的只读模型目录检查。Claude 本地使用中转原生 `/v1/messages`，已有离线样例验证请求格式、单次发送、响应文本提取、拒答与用量。真实生成兼容性留待获授权的技术预实验核实。中转目录和响应返回的模型名均无法独立证明上游身份。跨模型结果对应各自冻结的模型与服务渠道。[Anthropic Messages 协议](https://platform.claude.com/docs/en/api/messages/create)

离线 15 项单元测试、472 项模拟、随机顺序与数据隔离检查均通过。Study 1 的 16 次预实验已准备本地运行清单与未批准的授权模板，16 项均未发送。Study 2 沿用已有真实材料审批门槛。[离线验收与目录预检](offline_validation_claude_2026-12-15.json)
