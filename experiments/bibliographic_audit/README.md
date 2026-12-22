# Article-EX 独立文献真实性审计

本次审计覆盖历史 Study 1 的 366 个具体位置及 Study 1B 的 1,179 个具体位置。数据、检索记录、证据和判定分别保存，可回连原始推荐。计划位置、空占位、未解析回答和技术缺失保留独立分母。版本为自动复核及原刊证据快照，研究者终审待完成。

| 报告 | 内容 |
|---|---|
| [01 核验程序诊断](reports/01_原有核验程序诊断报告.md) | 系统性漏判及 Nine Sloughs 回归检查 |
| [02 全量审计协议](reports/02_全量文献真实性审计协议.md) | 冻结规则、证据等级与统计设计 |
| [03 跨数据库核验](reports/03_跨数据库检索与身份核验报告.md) | 重审口径、查询状态、审查快照 |
| [04 书目错误案例](reports/04_AI学术文献幻觉类型及典型案例.md) | 可追溯例证与严格拼接标准 |
| [05 真实性统计](reports/05_跨模型跨学科真实性统计分析.md) | 模型、学科、题名语种、提示 |
| [06 出版可见性](reports/06_出版可见性与文献真实性联合分析.md) | 从呈现到身份与合格作品 |
| [07 稳健性评估](reports/07_原有研究结论稳健性评估.md) | 敏感性、抽样和缺失界限 |
| [08 人工复核](reports/08_人工复核任务说明.md) | 证据要求及工作簿 |
| [09 写作建议](reports/09_核心研究发现与论文调整建议.md) | 有数据支持的主线及局限 |

[原始位置导出](data/all_recommendation_positions.csv) · [规范书目簇](data/normalized_bibliographic_records.csv) · [证据](data/verification_evidence.csv) · [逐位置判定](data/audit_results.csv) · [检索日志](data/retrieval_log.csv) · [待核验](data/unresolved_records.csv) · [Excel](manual_review/Article-EX_文献真实性人工复核工作表.xlsx)

[统计 CSV](tables) · [七张图的 SVG 与 330 dpi PNG](figures) · [冻结规则](protocol/README.md) · [源访问边界](verification/access.md)

公开复现从仓库根目录运行，需已有 V4 依赖及 pandas、numpy、matplotlib、openpyxl。使用微软雅黑或 Noto Sans CJK SC 查看图表。audit 与 retrieve 若要复放，需要原机的本地原始档案与元数据缓存。原始运行、提示、历史审核及论文稿件各自保留。核验结束后无新增模型请求。

```sh
python -m unittest experiments.bibliographic_audit.test_audit
python -m experiments.bibliographic_audit.analysis
python -m experiments.bibliographic_audit.workbook
python -m experiments.bibliographic_audit.quality
python -m experiments.bibliographic_audit.charts
python -m experiments.bibliographic_audit.report
```

人工填写的判定请另存，并通过位置 ID 或正向复核编号映射导入新审核事件。重新生成工作簿会覆盖空白模板。
