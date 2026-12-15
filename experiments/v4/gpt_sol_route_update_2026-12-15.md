# V4 GPT 路线更新

首轮 Study 1 技术预实验中，`gpt-5.6-terra` 的 4 次请求均收到中转站的 HTTP 503 和 `model_not_found`。按研究者要求，GPT 更新为模型广场截图中的 **`gpt-5.6-sol`**。现行协议 ID 为 `article_ex_v4_protocol_v1_r2_gpt_sol`。

## 选择依据与接入

- 截图显示 `gpt-5.6-sol` 的状态读数为 99.62%。当前账户的只读模型目录成功返回精确 ID。相同账户查 `gpt-6-sol` 和 `gpt-6.2-sol` 时，HTTP 返回 200 及应用层错误。
- OpenAI 官方文档列出 `gpt-5.6-sol`，支持 Chat Completions 和 `reasoning_effort=none`。V4 继续使用 mmh1 中转的 Chat Completions、4,096 输出 token 上限和 180 秒客户端超时。目录验证的范围限于模型条目，真实生成与中转上游身份仍待验证。 [OpenAI 模型说明](https://developers.openai.com/api/docs/models/gpt-5.6-sol)
- Claude、DeepSeek、Qwen 及两项研究的提示词、任务 ID、顺序和抽样保持原样。首轮技术预实验保存在原目录，现行协议使用独立运行目录和新清单。

## 预算与验证

截图标价按 CNY 每百万输入 2.40、输出 14.40 估算。沿用每次 2,048 输入、4,096 输出 tokens 的预算口径。中转实际账单待核实。

| 范围 | 请求数 | 人民币预留估算 | 美元预留估算 |
| --- | ---: | ---: | ---: |
| 新版 Study 1 技术预实验 | 16 | 1.063322 | 0.022119 |
| Study 1 正式实验 | 120 | 7.974912 | 0.165888 |
| Study 2 正式实验 | 320 | 21.266432 | 0.442368 |

四个模型的目录预检、16 项单元测试和新版 Study 1 的 16 项离线模拟通过。新版清单指纹为 `a67e138cb57b9b2f81d21096c2930713915aea7a9b842aff2c0dc2393f6dca86`。新版任务全部处于未发送状态，上一轮授权只适用于原清单。正式实验仍由现行协议的技术预实验门槛控制。
