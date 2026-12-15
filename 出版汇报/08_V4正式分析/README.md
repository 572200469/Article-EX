# V4 两项研究正式分析

[阶段摘要](阶段摘要.md)汇总 RQ1–RQ3 的回答、稳健性和下一步。[结果章节](结果章节.md)可直接用于课程报告，正文保留独立的采集与补采口径。

| 图表 | 回答的问题 | 可直接使用的文件 | 对应源数据 |
| --- | --- | --- | --- |
| 图1 自然推荐的出版证据构成 | 各样本确认了哪些渠道，有多少待核 | [PNG](图表/图1_自然推荐出版证据.png) · [SVG](图表/图1_自然推荐出版证据.svg) | [采集与敏感性口径](数据/study1_sample_and_robustness.csv) |
| 图2 五学科的期刊证据覆盖与集中度 | 学科之间的制度地域证据和期刊频次结构 | [PNG](图表/图2_学科期刊证据与集中度.png) · [SVG](图表/图2_学科期刊证据与集中度.svg) | [分层计数](数据/study1_stratified_results.csv) · [期刊频次和去重作品](数据/study1_verified_journals.csv) |
| 图3 两种提问语言与合格期刊证据覆盖 | 哪些模型×学科单元有可比的推荐证据 | [PNG](图表/图3_模型学科与提问语言.png) · [SVG](图表/图3_模型学科与提问语言.svg) | [组内语言比较](数据/study1_within_cell_language.csv) · [等权对照](数据/study1_equal_weight_language.csv) |
| 图4 地域标签反平衡效应 | 原样本与补齐情景的标签选择份额及区间 | [PNG](图表/图4_地域标签效应.png) · [SVG](图表/图4_地域标签效应.svg) | [分组估计](数据/study2_estimates.csv) · [配对区块](数据/study2_paired_blocks.csv) · [位置与缺失诊断](数据/study2_selection_and_missingness.csv) |

研究一的主要估计沿用最新待终审的来源证据，严格作品归属口径为主，纳入争议作品、补采、返回型号一致、排除GPT和同答去重均列为对照。图1的分母为实际前五推荐位置，图2为确认合格期刊位置，图3为各单元的实际前五推荐位置。研究二以原样本为主、补齐为敏感性分析，统计区间以论文对为重抽单位。图4的50%参照只适用于研究二的反平衡设计。

[输入文件及SHA-256](数据/input_hashes.json)记录本地受保护的来源版本。[关键统计](数据/headline_summary.json)保留表1和两项地域标签汇总的可机读数字。研究一的极端界限表达缺失证据，研究二的重抽区间衡量有限材料内的估计稳定性。仓库公开的是汇总及论文对区块数据，逐请求原始响应、授权与凭证留在本地。

安装 Matplotlib 与 NumPy 后，从仓库根目录使用已发布的 CSV 重绘四张图。Windows 导出的中文和西文分别使用微软雅黑与 Times New Roman。

```powershell
python -m experiments.v4.analysis.joint_result_figures
```

[制图代码](../../experiments/v4/analysis/joint_result_figures.py) · [实验协议与统计规则](../07_后续研究设计/V4实验协议/README.md)
