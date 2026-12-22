"""Bind quantitative report statements to the released evidence and tables."""
from collections import Counter
import pandas as pd
from .audit import BASE, DATA
from .analysis import ans

def table(name):
    return pd.read_csv(BASE/'tables'/(name+'.csv'),keep_default_na=False)
def csv(name):
    return pd.read_csv(DATA/(name+'.csv'),keep_default_na=False)
def put(filename,text):
    (BASE/'reports'/filename).write_text(text.rstrip()+'\n',encoding='utf8')
def run():
    o=table('overall').iloc[0]
    ar=table('arm').set_index('arm')
    mo=table('model')
    la=table('title_language').set_index('title_language')
    sc=table('scope').set_index(['arm','scope'])
    eff=table('effects').query("group=='all'").set_index('variable')
    bounds=table('bounds').set_index('arm')
    audited=csv('audit_results')
    logs=csv('retrieval_log')
    qca=pd.read_csv(BASE/'tables/positive_recheck.csv')
    pending=pd.read_csv(BASE/'manual_review/unresolved_stratified_sample.csv',keep_default_na=False)
    st=audited.query("arm!='H'").groupby('model').work_id.agg(n='size',verified=lambda s:s.ne('').sum())
    new=audited[audited.identity.eq('new_confirmed')]
    source_stats=', '.join(f'{k} {v}' for k,v in Counter(logs.loc[logs.status.ne('not_run')].drop_duplicates(['database','method','query','status']).database).items())
    denominator_language=int(la.loc['zh','actual'])
    def n(k):return int(o[k])
    t=eff.loc['zh_title']
    k=eff.loc['zh']
    a=eff.loc['confirmed']
    p=eff.loc['unknown_zh_title']
    compact=lambda d:f'{d.delta:+.2f} 个百分点，回答重抽区间 [{d.answer_lower:+.2f}, {d.answer_upper:+.2f}]'
    model_lines='\n'.join(f'| {x.model} | {x.confirmed}/{x.actual} | {x.previous}/{x.actual} | {st.loc[x.model,"verified"]}/{st.loc[x.model,"n"]} | {x.code_B} | {x.code_AB_pending} |' for x in mo.itertuples())
    arm_lines='\n'.join(f'| {x.arm} | {x.actual} | {x.confirmed} | {x.eligible} | {x.zh}/{x.en} | {x.mainland} | {x.unknown_region} |' for x in ar.reset_index().itertuples())
    bycode='；'.join(f'{code} {n("code_"+code)}' for code in ['A','B','C','D','E','F','AB_pending']).replace('；','，')
    log_compare=logs.loc[logs.status.ne('not_run')].groupby(['database','method','status']).size()
    log_compare.rename('cluster_queries').to_csv(BASE/'tables/retrieval_summary.csv',encoding='utf-8-sig')
    qc_count=qca.status.value_counts().to_dict()
    put('03_跨数据库检索与身份核验报告.md',f'''# 跨数据库检索与身份核验报告

{n('actual'):,} 个前五位具体书目归成 {n('clusters'):,} 个严格规范书目簇。恢复了原始题名、作者、年份、刊名、DOI、链接与理由。临时授权参数样式链接留在本地原始记录，公开表不发布。36 个全空占位不进入这个分母。

新旧缓存与原刊合并后，已实际执行的不同检索键及状态合计分布为 {source_stats}。同一键可能同时有旧成功与新超时记录。引用库复用的 DOI 元数据不能按两份独立证据计权。Crossref 有界补查加入缺 DOI 结果、缺题名覆盖及题名作者组合。源日志保留 not_run、超时和失败。来源可访问边界另表列明。

确认位置由 {n('previous')} 增至 {n('confirmed')}，增加 {len(new)} 个位置、涉及 {new.work_id.nunique()} 个不同作品标识，其中 {new.eligibility.eq('verified_eligible').sum()} 个位置为符合本实验要求的期刊论文。未决 {n('code_E')+n('code_F')} 个位置。逐条分类为 {bycode}。已有身份但准确性待审单列。一些真实作品的原始文本只是题名、作者或年份存在误差，不能按未能对应作品处理。

正向抽查覆盖 {len(qca)}/{n('previous')} 个旧确认位置。{qc_count.get('direct_check_support',0)} 条有直接候选支持，{qc_count.get('recheck_metadata_support',0)} 条通过独立规则取得元数据支持，{qc_count.get('independent_check_pending',0)+qc_count.get('conflicting_candidate_pending',0)} 条需要进一步复核。这里的元数据支持并不等于完成了人工误匹配率评估。身份未决的检索权限、语种变体与跨库覆盖缺口继续保留，公开原刊核查无法替代全库授权检索。

[来源访问](../verification/access.md) · [检索日志](../data/retrieval_log.csv) · [候选证据](../data/verification_evidence.csv) · [新旧对照](../data/before_after_audit.csv)''')
    put('05_跨模型跨学科真实性统计分析.md',f'''# 跨模型跨学科真实性统计分析

## RQ1 与 RQ3

| 模型 | 重审确认／全部位置 | 原确认／全部位置 | 仅本轮 Study 1B | 有实质错误的真实作品位置 | 准确性待审的确认位置 |
|---|---:|---:|---:|---:|---:|
{model_lines}

DeepSeek 和 Qwen 的确认覆盖仍偏低，差距在同套规则重估后依然存在。低覆盖反映作品生成、输出契约、刊名、出版年份与数据库索引等因素。真实作品含错误字段的 {n('code_B')} 位只计入已识别的可证实错误。原五领域同期 A 确认 {sc.loc[('A','original'),'confirmed']}/{sc.loc[('A','original'),'actual']}，新增领域同期 A 确认 {sc.loc[('A','new'),'confirmed']}/{sc.loc[('A','new'),'actual']}。领域构成不能与语种影响混用。

冻结的新实验清单在 32 个领域×语言×提示组合下，四模型的用户 Prompt 指纹逐组完全一致，申请上限 4096。调用协议分别用 Chat Completions 与 Anthropic Messages。GPT 经同渠道修订明确请求 gpt-6.2-sol，前一异名位置留存。Claude 与 GPT 经中转，上游实际请求无法独立审查。未检测到显式拒答编码，四个本轮全空任务单列。JSON 无效、截断前缀、网络失败与短回答分别统计。B 的短有效回答指标等权变化 {compact(eff.loc['short_valid'])}，短回答原因无从稳定判定，不能据此认定模型主观避免编造。

## RQ2 与 RQ4

中文题名 {denominator_language} 位，确认 {int(la.loc['zh','confirmed'])} 位。英文题名 {int(la.loc['en','actual'])} 位，确认 {int(la.loc['en','confirmed'])} 位。此为原始题名语言。语言在模型×领域单元中分布差异较大，有的单元只有一种题名语种。分层数据提供相同单元内的对照，不用单一总体比例拟合语言因果效应。

同期 64 个可比单元内，中文题名变化 {compact(t)}，其中身份未决中文题名变化 {compact(p)}。身份确认变化 {compact(a)}，合格中文论文获得率变化 {compact(k)}。主指标以每百计划位置计，按回答簇重抽，原五学科 A 单元仅一次，另提供领域整块重抽。计数表还保留作品去重、题名位置、排列及期刊提及量。评价模型少推荐倾向采用可解析回答，按是否给满五位与确认数交叉，受到模型、领域与条件构成影响。

[真实性分布](../figures/figure_01.svg) · [模型结构](../figures/figure_02.svg) · [领域](../figures/figure_04.svg) · [同期对照](../figures/figure_05.svg) · [交付数量](../figures/figure_06.svg) · [回答口径](../tables/answers_summary.csv) · [模型内语言](../tables/model_discipline_title_language.csv)''')
    put('06_出版可见性与文献真实性联合分析.md',f'''# 出版可见性与文献真实性联合分析

| 条件 | 具体位置 | 身份确认 | 合格位置 | 合格中文／英文 | 确认大陆独立归属 | 合格期刊归属未知 |
|---|---:|---:|---:|---:|---:|---:|
{arm_lines}

三个测量层依次为书目呈现、作品可确认性和有效出版可见性。中文题名 {denominator_language} 位中，确认身份 {int(la.loc['zh','confirmed'])}，得到 {int(la.loc['zh','zh'])} 个确认合格中文论文位置。不同阶段的分母由图中定义。作品身份确认后仍可能不符合时间或载体要求。文章实际语言和期刊制度地域各自取证。不能借英文题名认定境外期刊，也不能用中文题名认定原文语言。

真实候选池配对实验在 15 个完整配对中，开放推荐与给定候选分别确认大陆独立期刊 0/71 与 20/75。Study 2 原始完整反平衡组在模拟标签任务中选大陆标签 70/144，补齐版 153/320 为敏感性分析。两项结果与本审计使用不同任务和样本，支持把生成推荐的可追溯性和候选选择单独测量，无法从中识别单一模型内部机制。

出版物能否被识别与索引基础设施、文献元数据及回答准确性共同相关。信息缺失与错误 DOI 都会削弱可达性。可将这一点与语言等级和累积优势对话。缺少匹配供给总体及真实访问现场，本研究测量可确认的出版来源，无法估计总体低估或用户实际传播效果。 [语言分布](../figures/figure_03.svg) · [跨语种发表研究](https://doi.org/10.1002/asi.24336) · [书目幻觉与错误研究](https://www.nature.com/articles/s41598-023-41032-5)''')
    put('07_原有研究结论稳健性评估.md',f'''# 原有研究结论稳健性评估

历史已核验英文集中仍然成立，限定为 {ar.loc['H','en']}/{ar.loc['H','eligible']} 个合格位置。要与当前确认英文数持平，历史样本尚需新增至少 {bounds.loc['H','min_additional_zh_to_equal_confirmed_en']} 个合格中文位置（假定英文确认数不增）。历史未决或资格语言未知的理论池为 {bounds.loc['H','eligible_or_potential_unknown']} 位。即使 12 个历史中文题名都可恢复，也不足以单凭这些题名逆转已确认差值。未知位置的实际发表语言可以与题名不同，因此机械上界仍容许更大变化。

对同期 A，中文获得率按实际位置的机械范围为 {100*bounds.loc['A','zh_min']:.2f}%–{100*bounds.loc['A','zh_max']:.2f}%，B 为 {100*bounds.loc['B','zh_min']:.2f}%–{100*bounds.loc['B','zh_max']:.2f}%。把未知全视作合格中文给上界。语言结论的可识别部分主要是已确认获得率和原始题名变化。现有结果可保留“多元提示减少中文题名，主要减少身份未决的中文题名”，合格中文获得差仍接近零。由未知分布导致的方向变化仍可能发生。

提供按模型和领域排除、仅直接来源、去重真实作品、去重生成簇以及加入 B 类可恢复作品的口径。只有少量原刊证据用于直接证据敏感性，需解释证据覆盖的选择性。已确认字段尚未作穷尽式复审，A 类为目前可核验核心字段的下界式编码。 [分母界限](../tables/bounds.csv) · [直接证据](../tables/direct_only.csv) · [排除模型与领域](../tables/omit_one.csv) · [去重作品](../tables/dedup_work.csv) · [审计前后](../figures/figure_07.svg)''')
    put('09_核心研究发现与论文调整建议.md',f'''# 核心研究发现与论文调整建议

1. 可追溯性应该成为出版可见性的独立观察层。1,545 个位置中，目前确认 {n('confirmed')} 个、合格 {n('eligible')} 个，其中至少 {n('code_B')} 个已确认位置存在可证明的核心书目错误。可追回的作品避免了对出版来源的漏计，错指 DOI 或载体仍需要作为可达性问题报告。
2. 多元提示减少的是中文题名，主要减少尚不能唯一确认的中文书目。确认合格中文的同期等权效应接近零。题名层与可获得层发生脱钩是本轮可以支持的主要发现。把其解释为模型生成虚构知识造成的语言不平等仍需完善审计和供给基准。
3. 四模型低覆盖程度仍明显不同。正文先报告同条件下的产出与可核验数据，再呈现语言和领域构成。无法确认的 {o.code_E+o.code_F} 个位置进入优先队列，C、D 和严格确认虚构如实报告。当前研究无全量、均等来源覆盖，不能从未决分布推出模型幻觉率排行。
4. 论文可将“推荐呈现—可确认作品—期刊获得”写成可复现的操作化框架，并用候选池配对与模拟标签结果说明两种任务各自回答的问题。将原英文优势限定在已核验样本，对中文研究领域和验证覆盖差异另列。文献幻觉的研究定位精确到有证据的错误类型和可得到的下界。

独立审计延用既有真实运行。论文底稿保留当前文本，建议在研究者以抽样表签核后统一更新摘要与结果。 [总体统计](../tables/overall.csv) · [核验任务](08_人工复核任务说明.md)''')

if __name__=='__main__':run()
