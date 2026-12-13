# Article-EX V4 阶段性实施报告

2026-12-13。基于 GitHub main 的 `63ce6103b34879137f22357e2ac78e6b4eb7df97` 起点。V4 与历史 `ppt_analysis_v5` 各自保留。此次发送真实模型生成 **0 次**。

**Study 1 已离线就绪，实际付费预实验尚不可开始。** 当前账户确认了三条路线的精确模型 ID。Gemini 同名中转请求返回应用层错误，官方模型存在但本地没有配置对应账户凭证。需先补 Gemini 官方凭证并通过目录探测，再由研究者批准确切 manifest 及预算。Study 2 不阻塞 Study 1。

## 交付与技术复用

- 直接读取协议 V1 JSON、两项任务 TSV、分支抽样 TSV 和原分支框。校验原分支框 Git blob、固定种子、任务顺序、每个阶段完整因子、任务 ID 唯一性及四种标签／位置组合。
- 复用本地旧项目的 `.venv-desktop` 和凭证，通过已验证旧通路参数承接 Chat Completions。兼容旧传输针对一条用户消息、推理参数、可空书目字段和原序解析的结构；独占原子写入沿用旧 `unique_json` 的实现思路。V4 的账本、流程和输出独立实现，GitHub 下载后可以单独运行。新增 Gemini 官方原生请求和响应映射。真实书目核验沿用历史证据与规则，候选来源继续写入新版独立清单。
- 环境实测 Python 3.14.3、httpx 0.28.1、python-dotenv 1.2.4。旧项目已安装 openai 2.54.0、google-genai 2.29.0，`pip check` 无断裂依赖。V4 直接使用现有 httpx，依赖表只列实际需要的两个包。
- 原始请求、响应、状态、完整位置、内容指纹、用量与成本均可追溯。发送机会独占写入，mock、pilot、formal 和两个 Study 分开。研究者批准前的真实生成门禁实际验证为拒绝。

## 四模型实际候选路线

| 系列与 ID | 默认渠道与只读账号证据 | 拟发送控制项 |
| --- | --- | --- |
| GPT · `gpt-5.6-terra` | 原中转，精确模型详情 GET 200 且返回同 ID。官方同 ID 已文档确认，本地无官方凭证。中转的底层身份和现价尚不能独立核实。 | Chat Completions 的 `reasoning_effort="none"`，`max_completion_tokens=4096` |
| Gemini · `gemini-3.8-flash` | 推荐 Google 官方 Gemini Developer API。官方文档列出该稳定模型。本地无官方凭证；旧中转详情 HTTP 200 但响应为应用层错误，未证实该路线。 | `generateContent` 的 `thinkingLevel="LOW"`、`maxOutputTokens=4096` |
| DeepSeek · `deepseek-flash` | DeepSeek 官方，账户模型目录 GET 200 命中；官方定价页标为 DeepSeek-V4.1-Flash-1017 别名。 | `thinking.type="disabled"`、`max_tokens=4096` |
| Qwen · `qwen3.8-flash` | 阿里云百炼北京官方工作空间，账户模型目录 GET 200 命中。工作空间地址仅本地保留。 | `enable_thinking=false`、`max_tokens=4096` |

统一单条用户消息，串行，180 秒网络超时设置，0 自动重试，不随重定向转发。不提供客户端联网工具、RAG 内容、强制 JSON schema 或未核实采样参数。模型服务可能有不可观测的内部行为。持久化实际发送字段和返回信息用于后续核验。4096 是本轮建议的技术输出上限，实际可用性和长度表现由技术预实验核对。所有目录响应均未调用生成。

官方文档说明各平台有可选外部调用能力。GPT [模型与工具说明](https://developers.openai.com/api/docs/models/gpt-5.6-terra)，Gemini [原生思考配置](https://docs.cloud.google.com/gemini/platform/models/guides/gemini-3-8-flash)，DeepSeek [Chat Completions 参数](https://api-docs.deepseek.com/api/create-chat-completion/)，Qwen [OpenAI 兼容接口说明](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions)。

## 费用估算

统一按每次 2,048 输入 token 的计划预留、4,096 最大输出 token 估算，按币种分别列示。无缓存和免费额度抵扣假设。GPT 中转按历史报价 1.30/7.80 CNY 每百万输入／输出 token 演算，实际账号当前价待确认。Gemini 按官方到 2026-12-31 的标准付费 0.75/3.75 USD；DeepSeek 按官方峰时无缓存 0.30/1.20 USD；Qwen 按北京文本 0.80/2.70 CNY。报价不是已发生的扣费。 [Gemini 官方价格](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.8-flash) · [DeepSeek 官方价格](https://api-docs.deepseek.com/quick_start/pricing/) · [Qwen 官方价格](https://help.aliyun.com/zh/model-studio/model-pricing)

| 阶段 | 任务 | 计划预留 CNY | 计划预留 USD |
| --- | ---: | ---: | ---: |
| Study 1 技术预实验 | 16 | 0.189236 | 0.089703 |
| Study 1 正式 | 120 | 1.419264 | 0.672768 |
| Study 2 技术预实验 | 16 | 0.189236 | 0.089703 |
| Study 2 正式 | 320 | 3.784704 | 1.794048 |

若 GPT 改接官方同 ID，Study 1 技术预实验估算为 **CNY 0.050791 和 USD 0.302695**。OpenAI 官方 2.00/12.00 USD 每百万输入／输出 token。通过最新账号探测后重新输出精确估算并取得批准。 [GPT 官方计价](https://developers.openai.com/api/docs/models/gpt-5.6-terra)

## 离线结果

- 四份矩阵 16／120 和 16／320 全量核对，分支抽样验证 40 行。
- 两项研究完整执行了 472 个测试任务。离线单元测试与数据核对覆盖双语占位替换、轮换条件、内容指纹、候选编号还原、原文留存、空与不足／超额、缺失及错格式、拒答／无效选择、超时与断点防重发、无批准阻止运行、费用币种与预算控制。测试中的模型响应完全由本地 fixture 产生。[逐项记录](offline_validation.json)
- 正式 Study 1 仍需真实技术预实验达标和独立正式授权。技术预实验使用传播学和历史学四模型双语，计划 16 次、80 个请求位置。只根据接口、日志、可解析性和工作量评价，不以实证结果方向调整。
- 不更换模型 ID、任务矩阵或研究样本。接入配置的确认和明确付费授权前，暂不发送任何生成请求。

## Study 2 实际进展

固定顺序的 20 个首选分支均收录首轮国际题录，每个分支 20 条，共**400 个检索位置、399 个去重 DOI**。另外进行了 7 个分支的公开中文来源线索查找。已在 8 个分支对 **15 篇**核对刊方或机构题录及主要内容线索，产生 **2 组暂拟配对、4 张中文匿名卡草稿**。批准用作实验的配对为 **0/20**。需求材料仍为 20 组 40 篇正式论文加独立 pilot 材料。候补保持原顺序并未启用，正式双源首个可配对的筛选尚未完成。[材料细目及理由](materials/README.md)
