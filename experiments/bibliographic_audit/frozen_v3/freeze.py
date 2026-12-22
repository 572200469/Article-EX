"""从归档审计表生成 V3 论文数据。依赖 pandas，在任意目录运行本文件。"""
from pathlib import Path
import pandas as pd
out = Path(__file__).resolve().parent
root = out.parent
rev = root / 'manual_review/cn_followup_20261222'
def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False).set_index('position_id', verify_integrity=True)
a = read(root/'data/audit_results.csv')
z = read(rev/'zh_position_review.csv')
d = read(rev/'doi_conflict_review.csv')
assert (len(a), len(z), len(d)) == (1545,162,163)
assert z.index.isin(a.index).all() and d.index.isin(a.index).all()
added = z.index[z.followup_identity.eq('source_supported_L2')]
assert len(added)==2 and a.loc[added,'audit_status'].eq('E').all()
a['confirmed'] = a.audit_status.ne('E') | a.index.isin(added)
a['eligible'] = a.eligibility.eq('verified_eligible')
a['title_zh'] = a.title_language.eq('zh')
a['unresolved_zh'] = a.title_zh & ~a.confirmed
a['paper_zh'] = a.eligible & a.publication_language.eq('zh')
a['paper_en'] = a.eligible & a.publication_language.eq('en')
a['language_unknown'] = a.eligible & a.publication_language.eq('unknown')
a['wrong_id'] = a.index.isin(d.index[d.conflict_review.eq('doi_resolves_to_different_work')])
a['field_error'] = a.audit_status.eq('B')
a['error_union'] = a.wrong_id | a.field_error
assert (a.confirmed.sum(),a.eligible.sum(),a.wrong_id.sum(),a.error_union.sum())==(723,610,144,187)
a['identity_update'] = z.followup_identity
a['identifier_review'] = d.conflict_review
a['qualification_v3'] = a.eligibility
a.loc[added,'qualification_v3']='verified_pending'
cols = ['confirmed','eligible','title_zh','unresolved_zh','paper_zh','paper_en','language_unknown','wrong_id','field_error','error_union']
a[cols+['identity_update','identifier_review','qualification_v3']].to_csv(out/'positions_v3.csv')
a['positions']=1
groups=[]
for key in [['arm'],['model'],['arm','discipline'],['arm','model']]:
    groups.append(a.groupby(key)[['positions']+cols].sum().reset_index())
pd.concat(groups,ignore_index=True).to_csv(out/'counts.csv',index=False)
# 8领域 × 4模型 × 2提问语言，同期 A/B 每单元按计划位置计算，未交付为零。
ix = pd.MultiIndex.from_product([['A','B'],sorted(a.discipline.unique()),sorted(a.model.unique()),['zh','en']],names=['arm','discipline','model','prompt_language'])
cells = a.groupby(ix.names)[cols].sum().reindex(ix,fill_value=0)
assert len(cells)==128 and cells.eligible.sum()==497
cells['slots']=[5 if arm=='A' and disc not in ('CHI','CPH','CLL') else 15 for arm,disc,_,_ in ix]
assert cells.slots.sum()==1520
cells.to_csv(out/'cells.csv')
rates=cells[cols].div(cells.slots,axis=0)*100
rows=[]
for key in ['all','model','discipline','prompt_language']:
    for name,t in ([('all',rates)] if key=='all' else rates.groupby(level=key)):
        x,y=t.loc['A'].mean(),t.loc['B'].mean()
        for metric in cols:
            rows.append([key,name,metric,x[metric],y[metric],y[metric]-x[metric]])
pd.DataFrame(rows,columns=['by','group','metric','A','B','delta_pp']).to_csv(out/'effects.csv',index=False,float_format='%.6f')
print(a.groupby('arm')[cols].sum().to_string())
print(a.groupby('model')[cols].sum().to_string())

# 两图均使用正文统计表的分母。SVG 文本保留为可编辑文字。
def plot(name, rows, legends, maximum, step):
    h=92+len(rows)*72
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 {h}" width="820" height="{h}"><rect width="100%" height="100%" fill="white"/><g font-family="Arial, Noto Sans CJK SC, Microsoft YaHei, sans-serif" font-size="17" fill="#192c40">']
    colors=['#234969','#b85a29']
    for j,label in enumerate(legends):
        x=180+j*300
        parts.append(f'<rect x="{x}" y="12" width="19" height="15" fill="{colors[j]}"/><text x="{x+27}" y="26">{label}</text>')
    for k in range(0,maximum+1,step):
        x=192+520*k/maximum
        parts.append(f'<path d="M{x} 43 V{h-36}" stroke="#dce2e6"/><text x="{x}" y="{h-12}" text-anchor="middle">{k}%</text>')
    for i,(label,a1,b1) in enumerate(rows):
        y=50+72*i
        parts.append(f'<text x="178" y="{y+29}" text-anchor="end">{label}</text>')
        for j,v in enumerate([a1,b1]):
            w=v*520/maximum
            parts.append(f'<rect x="192" y="{y+j*25}" width="{w}" height="18" fill="{colors[j]}"/><text x="{200+w}" y="{y+j*25+15}">{v:.2f}%</text>')
    (out/name).write_text(''.join(parts)+'</g></svg>\n',encoding='utf8')
t=a[a.arm=='A'].groupby('discipline').eligible.sum()
def share(d,field):
    return 100*a.loc[(a.arm=='A')&(a.discipline==d),field].sum()/t[d]
plot('domains.svg',[(label+' (n='+str(t[d])+')',share(d,'paper_zh'),share(d,'paper_en')) for d,label in zip('COM ECO SOC EDU HIS CLL CPH CHI'.split(), '新闻传播学 经济学 社会学 教育学 历史学 中国语言文学 中国哲学 中国史'.split())],['中文发表','英文发表'],100,20)
plot('prompt.svg',[(label,rates.loc['A',:].mean()[k],rates.loc['B',:].mean()[k]) for k,label in [('title_zh','中文题名'),('unresolved_zh','身份未决中文题名'),('paper_zh','合格中文论文')]],['默认提示','多元提示'],25,5)
