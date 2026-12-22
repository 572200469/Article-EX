# Study 1B 多元出版来源提示与学科拓展

2026 年 12 月 22 日完成 304 个独立发送任务，获得 278 份可解析回答、1,179 个具体推荐位置。历史 Study 1 的 120 项另作历史基线，原候选池配对实验和 Study 2 模拟标签实验各自保留。发行版为证据审核快照，待研究者终审。

| 报告 | 内容 |
|---|---|
| [01 设计与冻结协议](reports/01_补充实验设计与冻结协议.md) | 研究问题、同期比较、纳入与统计规则 |
| [02 执行与样本说明](reports/02_补充实验执行与样本说明.md) | 发送、技术缺失、GPT 型号修订、预算和用量 |
| [03 文献身份及跨语言核验](reports/03_文献真实性及跨语言核验报告.md) | 逐条来源、中文数据库限制、未决项 |
| [04 统计与稳健性](reports/04_统计分析与稳健性检验.md) | 单元等权、回答聚类、敏感性和桥接 |
| [05 核心发现](reports/05_核心研究发现与理论解释.md) | 三个研究问题及解释边界 |
| [06 论文修订建议](reports/06_论文修订建议与论证框架.md) | 结果章节与理论讨论组织 |

- [冻结任务、原始 Prompt 与请求参数](tasks.json) · [授权型号修订](amendment.json)
- [逐任务响应审计](processed/answers.csv) · [前五位逐条证据](processed/positions.csv) · [待核验队列](processed/queue.csv) · [检索覆盖](tables/query_coverage.csv)
- [统计表](tables) · [五张 SVG 及 340 dpi PNG](figures) · [人工式来源核对与语种修正](verification)

## 复现

从仓库根目录运行以下命令。需安装项目的 V4 依赖以及 pandas、numpy、matplotlib。图表使用微软雅黑，缺少时使用 Noto Sans CJK SC。

```sh
python -m experiments.v4_supplement.stats
python -m experiments.v4_supplement.quality
python -m experiments.v4_supplement.balance
python -m experiments.v4_supplement.charts
```

复现统计使用公开快照和仓库中原 Study 2、独立候选池配对的数据。期刊记录是基于当时证据的判定。作品、语言和归属证据可在审查后迭代。复核代码 review 及发送审计 export 需要本地私有运行档案和元数据缓存。公开数据只包含允许公开的字段与来源链接。授权内部文件、凭证和完整原始响应留在本地。
