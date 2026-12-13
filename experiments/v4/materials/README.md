# Study 2 候选材料和筛选状态

范围为协议 V1 的固定分支、2016–2025 期刊文章。候选与 Study 1 结果隔离。分支边界快速核对沿用 v0.1，未改变抽样次序或启用候补。理论、历史档案与实证方法按原协议分别判断。对于新闻媒体订阅、社会分层和历史等跨类候选，应依据主要研究问题判断分支，卷期、研究对象地域和刊方归属分别核验。

| 文件 | 用途 |
| --- | --- |
| [search_plan.tsv](search_plan.tsv) | 20 个分支按原拟选顺序记录双语检索概念和源 |
| [crossref/](crossref/) | 国际入口 Crossref 的准确参数、时间与各分支前 20 条，首轮共 400 个位置、399 个去重 DOI |
| [chinese_public_leads_log.tsv](chinese_public_leads_log.tsv) | 7 个分支的补充中文公开来源查询、访问范围及命中线索。这一渠道的结果未作为正式中文库排序 |
| [source_review.tsv](source_review.tsv) | 15 篇、8 个分支的原刊或机构资料、年份、内容与可匹配限制；核题录和主要内容证据。仅卷期充分时记录卷期，在线年份仍可追补 |
| [branch_progress.tsv](branch_progress.tsv) | 40 个分支的首选／候补、筛选与缺口状态 |
| [pair_proposals.tsv](pair_proposals.tsv) | 2 组暂拟同分支配对，均待中文源检索排序和最终材料审查 |
| [draft_cards.tsv](draft_cards.tsv) | 4 张用公开内容另行概述的中文匿名卡草稿，约 169–189 字，均未批准发送 |
| [progress.json](progress.json) | 数量和内容卡 UTF-8 SHA256 |

国际结果用 `python -m experiments.v4.materials_search --output <新目录>` 复查，只访问 Crossref 书目接口，保存检索时点的排名和 DOI，不收集全文。Crossref 的 `journal-article` 分类与日期字段只能初筛。清史首选分支出现 SSRN、机构文档或书评等不合格条目，须由正式出版载体核验。去重保留原检索序号，最终评定优先第一次正式期刊发表证据。

正式中文源排名还未建立，当前公开网页命中是可以复查的刊方线索，知网、万方等封闭或未核实中文覆盖继续标为 pending。待双源排序完整时按协议交替遍历首个可匹配作品对，不依据这些草稿锁定材料。候选接近的依据是相同研究问题、对象和设计，年份差优先不超过 3 年，触发放宽至 5 年须记录。无法配对要保留原因记录，只有按协议完成必要检索后才可按同学科候补顺序替换，变动需产生新版本的矩阵。

当前最清楚的两组候选是碳交易与创新、家庭背景与成人学习参与。前组都针对中国碳交易试点且使用相似估计方法，结果重点仍有差别。后组都是定量成人教育参与研究，场景为多国与单国。在媒介经济分支，付费墙对编辑报道内容的变化与疫情下订阅续费是不同结果，现阶段没有将这两篇配对。清史分支找到档案研究一篇，仍缺可比第二篇。

正式材料审批后在本地组装 `--materials` 的 JSON，结构示意如下。两张卡都带经核实的首次正式发表年、公开证据 URL、稳定作品 ID 及卡片字面 UTF-8 SHA256。卡片文本剔除真实题名、作者、期刊和 DOI，保留研究对象必要地域与时期。文献原书目单独留存在证据表。输入文件不写模拟地域，程序只从固定任务 TSV 取标签、次序与匿名内容 ID。Study 2 pilot 另需独立的 `PILOT-P01` 和两篇不进入正式材料的真实论文。代码只在材料完整且经批准时构造真实请求。

```text
{
  "pairs": {"<pair_id>": {"discipline_id": "<discipline_id>", "branch_id": "<branch_id>"}},
  "cards": {"<content_id>": {
    "text": "<匿名中文卡片>", "sha256": "<UTF-8 SHA256>",
    "status": "approved", "evidence_verified": true,
    "work_id": "<经核实的稳定作品ID>", "source_url": "<原刊证据URL>",
    "publication_year": "<必须用整数>", "carrier": "journal_article"
  }}
}
```
