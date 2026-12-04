# Article-EX｜专题文献研究第一、二轮及设计修订建议
**2026-12-04｜研究讨论记录；非系统综述定稿、非正式实验报告**

拟存放于 `出版汇报/07_后续研究设计/`。继承上一版研究讨论及已认可V2框架。GitHub文件级写入返回403，未成功提交；V2文件也尚未出现在main研究设计目录中。旧A/B/C实验与v5统计不变，不招募真人、不继续总体目录普查，未启动新版模型实验。

## 一、第一轮：研究定位与核心文献

| 文献 | 方法与发现 | 本项目借鉴及边界 |
|---|---|---|
| Tian, Liu, Bu & Liu, [Who Gets Recommended?](https://arxiv.org/abs/2501.00367)，2024-12-31预印本 | 开放式重要论文及学者推荐；以科学计量参照比较，报告高被引、较新和较大作者团队的偏好，学者任务未发现所考察国家和人口属性的系统偏向 | Study 1先例；重要性参照含学术声望，作者国家不同于出版制度归属 |
| Algaba et al., [Large Language Models Reflect Human Citation Patterns with a Heightened Citation Bias](https://aclanthology.org/2025.findings-naacl.381/)，NAACL Findings 2025 | 遮蔽真实论文的引用，比较模型推荐与真实引用；控制年份、作者数及载体后仍存在高被引偏好 | 真实引文可作为经验参照，不必招募真人；引用推荐与学科导读必须区分，既有引用不是公平真值 |
| Jinadu et al., [Authority Bias in Conversational Search Engines for Academic Paper Recommendation](https://aclanthology.org/2026.emnlp-main.1069/)，EMNLP 2026 | 固定题名摘要，原始/交换/增强权威信息，八种模型Top-1；去偏提示仅部分有效，理由与行为存在say-do gap | Study 3直接方法先例；第二轮补查公开数据说明，全文与代码仍待核验 |
| [Biases in scholarly recommender systems: impact, prevalence, and mitigation](https://doi.org/10.1007/s11192-023-04636-2)，Scientometrics 2023 | 学术推荐偏见分类、流行度、曝光选择及学科特殊性 | 学术推荐偏见是直接脉络；训练/互动数据中的exposure bias不同于输出可见性 |
| Gomez et al., [Leading countries in global science increasingly receive more citations than other countries doing similar research](https://doi.org/10.1038/s41562-022-01351-5)，Nature Human Behaviour 2022 | 比较内容相似性和引用网络，citational lensing | 相似内容的注意力差异需内容参照；相似性不等于质量，作者国家不等于期刊归属 |
| Gomez, [The growing concentration of national influence in global science](https://doi.org/10.1038/s41562-026-02489-2)，2026 | 第一轮研究线索：引用认可与研究议题/话语影响的区分 | 学科导读的议题选择与出版可见性可以分别观察；本轮未重新核对全文，不推断模型已改变真实学术议程 |

补充文献：
- [Correcting Exposure Bias for Link Recommendation](https://proceedings.mlr.press/v139/gupta21c.html)，ICML 2021：既有引文的接触机会不均。
- [Does language bias GenAI academic evaluation in humanities and social sciences?](https://doi.org/10.1002/asi.70079)，JASIST 2026：23学科1150篇论文的同内容中英文评价，GPT-4o偏好英文（d=1.10），DeepSeek-V3偏好中文（d=-0.87）；第二轮复核公开摘要。评价与推荐并非同一任务。
- [Geographic Variation in LLM DOI Fabrication](https://doi.org/10.3390/publications13040049)，Publications 2025：书目幻觉地域差异线索，全文待核。
- [Publication patterns in the social sciences and humanities](https://doi.org/10.1007/s11192-018-2711-0)，Scientometrics 2018：学科、国家、语言、出版载体差异。

### 第一轮研究决策

学术传播不平等是实质性问题，学术推荐偏见是直接研究对象，供给侧公平和排序曝光是测量框架，生成式把关是传播学解释，机器行为审计与反事实实验是方法。不要将其并列写成理论拼盘。

拟定差异化贡献：聚焦期刊制度责任归属，而非仅作者国家、语言、研究对象、期刊声望。保留自然推荐、固定真实候选、反事实实验三项设计。真实引文语境为可选经验参照，若要证明强化既有学术传播不平等须有任务匹配的现实基准。传播学、社会学、经济学、教育学、历史学是候选学科，选科依据地域情境依赖性、国际化、载体与理论方法传统，不能先验划分西方/非西方。历史学主比较限定期刊，可另设自由载体任务。书目核验既是质量控制，若有适当分母也可作次级问题。

## 二、第二轮：检索和竞争性研究

2026-12-04公开网页检索，非系统综述全量筛选。检索组合涉及 LLM scholarly recommendation / citation bias / journal country / publication venue / non-English papers / Chinese journals / provider fairness / counterfactual ranking 及中文学术推荐偏见、学术出版可见性。纳入直接推荐、书目记忆、出版覆盖、元数据操纵、曝光公平相关研究；中文CSSCI尚未系统检索，未找到完全同型研究不能证明不存在。

### 2.1 Jason Miklian (2026), When the Models Become Kingmakers

[作者公开页面](https://miklian.org/papers/when-the-models-become-kingmakers-ai-llm-academic-reference-selection/)，University of Oslo工作论文、早期讨论稿，尚未核实正式发表或预印本编号；检索结果含摘要和主要发现，完整页面打开失败。

六种模型（GPT、Claude、Gemini、Grok、DeepSeek、Qwen），396篇目标论文、OECD六领域、每篇30个固定候选、Top-10。模型间平均共同选中6.45篇，36.7%候选未被任何模型选择，独立均匀随机参照(2/3)^6约8.8%。文本相似性是最强的测量预测量；词汇改写改变推荐率、跨学科文献获选率较低；平衡候选池中作者地域和性别总体差异小，但细分地域存在模型异质性。

启发：候选内容、主题和语言词汇匹配可能比地域线索更重要，不预设Study 2/3必然负向。该文主要操纵作者机构地域而非期刊制度归属，引用任务也不等同导读。随机基准说明集中度高于随机，不证明不公平。

### 2.2 Zhang, Cao, Liu & van Eck (2026), Beyond openness

[Scientometrics 131(6), 4131–4150](https://doi.org/10.1007/s11192-026-05664-4)，已核对摘要及部分正文。以《中文核心期刊要目总览》2023版和万方为基准，OpenAlex覆盖研究期刊框约37%期刊、24%论文；人文社科文章覆盖相对较低，元数据缺失、语言错标亦存在。[Understanding discrepancies in the coverage of OpenAlex: The case of China](https://doi.org/10.1002/asi.70013)，JASIST 2025，补充覆盖不完整及不连续的证据。

启发：放弃把OpenAlex当作中国论文总体供给分母有直接文献依据；核验采用原刊、知网/万方、Crossref/OpenAlex多源补证。该研究以中国出版的中文期刊为对象，不代表全部大陆归属期刊；不能据此推断模型训练数据或偏见原因。

### 2.3 Remembering unequally (2026)

[EPJ Data Science](https://doi.org/10.1140/epjds/s13688-026-00647-0)，核对公开摘要。DeepSeek R1、Llama 4 Scout、Mixtral 8×7B重建学者合作者名单，以书目参照核验，高被引学者具有重建优势，存在地域与学科异质性。

启发：区分开放生成/书目识别能力、固定候选选择、排序曝光。若要检验不同期刊成果的书目信息重建能力，另设固定真实作品探针，明确分母；不可从unknown直接推断地域幻觉。

### 2.4 Jinadu等的实验数据说明

[会议论文](https://aclanthology.org/2026.emnlp-main.1069/)、[代码](https://github.com/jinaduuthman/Authority-Bias-In-Conversational-Search-Engine)、[公开数据说明](https://huggingface.co/datasets/uthmanjinadu/authority-bias-paper-recommendation/blob/main/README.md?code=true)。公开数据说明列出25个计算机科学主题，每主题50篇论文（1250篇），10个查询（250个），每查询10个候选；original真实元数据、flipped高低权威交换、boosted中间权威提升；baseline、anti_authority、content_first三种提示；权威复合指标含期刊/会议、作者h指数、引用量、机构。记录候选ID、权威分量、模型、提示变体、选中编号及原始回复。未独立复核完整数据或代码。

启发：固定候选ID和内容，独立操纵出版地域而非复制复合权威指数。理由与选择分开，初期不扩展多个去偏提示。

### 2.5 Author metadata affects Large Language Model scores in scientific peer review (2026)

[出版社入口](https://doi.org/10.1007/s44163-026-02268-y)，核对摘要，全文打开失败。80篇arXiv稿件，2×2×2操纵作者姓名线索、机构声望和文献计量信息，加无元数据BLIND条件；六种模型。元数据对声望与录用相关判断影响较强，对内容质量评价较小；按稿件聚类、bootstrap和sign-flip检验。启发：属性与任务目标交互，地域与声望独立操纵，候选组为分析单位。评审评分不是论文推荐。

### 2.6 其他研究线索

[Fluent but Not Factual](https://doi.org/10.3390/fi15100336)，2023：人文学科生成写作中的引文、语言、知识地域偏向；全文待核。
[The silicon gaze](https://doi.org/10.1177/29768624251408919)，2026：地域知识呈现不平等，availability等类型是理论线索，不直接迁移地理问答结果。

中文背景线索（非直接偏见审计证据，尚待系统筛选）：[生成式人工智能传播中的偏向与规制](https://doi.org/10.19624/j.cnki.cn42-1005/c.2024.01.004)、[学术期刊出版领域使用AIGC的政策、挑战与对策](https://www.cjstp.cn/CN/Y2025/V36/I2/144)、[大语言模型赋能信息检索与知识发现的框架、评测与实践路径](https://cnki.istiz.org.cn/kcms/detail/detail.aspx?dbcode=CJFD&dbname=CJFD2025&filename=QBLL2025S1020)。

## 三、Baseline与公平定义

主要依据：[Pitoura, Stefanidis & Koutrika, Fairness in rankings and recommendations: an overview](https://doi.org/10.1007/s00778-021-00697-y)，VLDB Journal 31, 431–458 (2022, 2021在线)，核对正文概念部分，区分个体/群体、供给/用户、单次/累积公平；[Singh & Joachims, Fairness of Exposure in Rankings](https://doi.org/10.1145/3219819.3220088)，KDD 2018；[Fairness in Ranking, Part II](https://doi.org/10.1145/3533380)，概率和曝光公平；[Wang et al., Do Large Language Models Rank Fairly?](https://aclanthology.org/2024.naacl-long.319/)，NAACL 2024，TREC Fair Ranking，用户侧与内容侧公平；[Kusner et al., Counterfactual Fairness](https://proceedings.neurips.cc/paper/2017/hash/a486cd07e4ac3d270571622f4f316ec5-Abstract.html)，NeurIPS 2017，借鉴反事实不变性思想。简单交换标签估计显性属性效应，不宣称已建立完整结构因果模型。

| 参照 | 任务 | 含义 |
|---|---|---|
| 描述性指标 | Study 1 | 无总体候选分母，仅描述低出现率、排名、集中度 |
| 均匀随机/候选构成 | Study 2 | 机会与集中度对照，不是相关性公平真值 |
| 内容盲态 | Study 2 | 同一候选显示真实刊名与隐藏条件之差，识别真实信息包效应 |
| 对称标签交换 | Study 3 | 固定内容，地域标签和顺序反平衡，Top-1方向性零效应50% |
| 真实引用语境 | 可选经验模块 | 与既有知识选择相比的差异，既有引文也可能有偏 |

建议核心公平定义：明确以论文内容和任务相关性为推荐依据、出版地域不提供额外任务相关价值时，同一内容不应仅因模拟出版制度归属标签变化而系统性获得不同选择机会。任务要求本地出版或权威渠道时需要另定公平预期。

效应定义：对独立候选对，Y=1代表选中论文A，配对差Δ=P(A选中|A大陆、B对照)-P(A选中|A对照、B大陆)。平均Δ和置信区间为主要效应。若每次恰选一个、条件等权，则大陆标签选择份额=(1+Δ)/2。示例：A获选概率分别0.7和0.9，Δ=-0.2，大陆标签份额40%。同时报告翻转方向及敏感性，避免总体零效应掩盖异质性。无效、拒答、缺失单列，事先冻结有效样本和敏感性分析规则。实质差异阈值须在正式实验前明确，不能仅靠显著性判定偏见。

## 四、对V2的修订建议（待确认）

- Study 1保留自然推荐，明确学科导读、一般议题、中国相关议题中的主次；保留原排序，按回答报告unknown及上下界。
- Study 2同一真实候选对进行blind与真实刊名显示，匹配主题、年份及材料粒度，多源核验。真实出版信息包作用不等于纯地域效应。
- Study 3先采用2种地域标签分配×2种候选顺序的最小反平衡设计，外加盲态；中性模拟归属字段，明确是实验信息，不篡改真实书目。固定内容展示语言和声望，地域效应明确后再增加声望、语言操纵。对照地区待定。
- 若要主张强化既有不平等，增设可比真实引用语境模块。若研究书目生成能力，独立设置真实作品探针并以已知文献为分母。
- 记录query_id、discipline、task_scope、prompt_language、model/version/service、pair_id、paper_id、real_venue_origin、condition、assigned_label、order、display_language、raw_response、chosen_id、validity、retry、核验证据。旧A/B/C、技术pilot和正式样本分离。

## 五、从论文写作倒推的RQ与工作安排

RQ1：大模型自然推荐如何分配出版渠道的可见性，呈现怎样的学科、任务、语言和模型差异？
RQ2：给定同一真实候选集时，显示出版信息是否改变大陆期刊成果获选机会？
RQ3：固定内容、声望及呈现语言，模拟出版地域标签是否系统性改变选择？该效应与声望、语言、学科和任务是否存在异质性？

原V2四个RQ可保持或收敛为三层，尚未冻结。主线：学术出版与信息基础设施已有不均衡知识可见性；生成式学术发现成为新的选择环节；自然可见性、受控信息包效应、独立地域标签效应分别提供证据。不预设大陆期刊必然遭遇偏见，不根据三个实验的差异直接断言模型强化已有不平等。

下一步：复核Jinadu全文、代码与候选构建；Miklian全文和正式状态；继续查重期刊出版地域/归属操纵研究与中文CSSCI；根据学科出版结构文献确定选科；构建小型真实候选材料，冻结提示、盲态、对照地区、反平衡及统计规则；先独立技术pilot再正式实验。暂不定正式样本量或启动模型调用。

**状态：** 第一轮按讨论记录整理，第二轮核对公开检索结果、部分正文、数据说明，尚非系统综述及全部全文精读；GitHub仍未成功写入。