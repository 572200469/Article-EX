"""在仓库内运行本脚本，依赖 pandas、numpy。输出论文第四章四幅 SVG。"""
from pathlib import Path
import numpy as np
import pandas as pd
from itertools import product
out=Path(__file__).resolve().parent
root=out.parents[2]
src=root/'出版汇报/08_V4正式分析/数据'
a=pd.read_csv(root/'experiments/bibliographic_audit/data/audit_results.csv')
assert len(a)==1545 and a.position_id.is_unique
a['en']=a.title_language.eq('en')
a['cn']=a.eligibility.eq('verified_eligible') & a.publication_language.eq('zh')
a['req']=a.position_id.str.split('/').str[0]
m=['GPT','Claude','DeepSeek','Qwen']
f=['COM','ECO','SOC','EDU','HIS']
names=['新闻传播学','经济学','社会学','教育学','历史学']
d=a[a.discipline.isin(f)&(a.arm!='B')]
t=a[~a.discipline.isin(f)]
assert (len(d),d.en.sum())==(558,539)
# 在固定的24个单元内，按条件独立重抽3次完整请求，缺失请求计零条。
g=t.groupby('req').agg(n=('en','size'),en=('en','sum'),cn=('cn','sum'))
keys=['S1B-%s-%s-%s-%s-%d'%k for k in product(['CHI','CLL','CPH'],m,['zh','en'],'AB',[1,2,3])]
assert set(g.index)<=set(keys)
x=g.reindex(keys,fill_value=0).to_numpy().reshape(24,2,3,3)
rng=np.random.default_rng(20261223)
w=rng.multinomial(3,[1/3]*3,size=(10000,24,2))
y=np.einsum('bsar,sark->bak',w,x)
def stats(z):
    return np.stack([z[...,1]/z[...,0],z[...,2]/360],axis=-1)*100
print('英文题名份额、每百计划位置合格中文论文',stats(x.sum(axis=(0,2))))
print('B-A 95%百分位区间',np.percentile(np.diff(stats(y),axis=1)[:,0,:],[2.5,97.5],axis=0))
print('逐一剔除模型',[(k,round(t[t.model!=k].groupby('arm').en.mean().diff().iloc[-1]*100,2)) for k in m])
p=pd.read_csv(src/'逐项公开数据/study1_reviewed_positions.csv')
p=p[p.in_original_formal & p.eligibility.eq('eligible_journal_article')]
assert len(p)==113
v=[(p.groupby(k).model_family.transform('nunique')>1) for k in ['work_id','journal_key']]
assert [i.sum() for i in v]==[45,75] and (~v[0]&v[1]).sum()==30
q=pd.read_csv(src/'独立补充实验/paired_differences.csv')
q=q[q.usable_pair]
assert len(q)==15 and q.natural_mainland.sum()==0 and q.candidate_mainland.value_counts().to_dict()=={1:10,2:5}
r=pd.read_csv(src/'地域效应稳健性.csv')
r=r[r.scope=='总体']
assert list(r.pairs)==[9,14,20]
ink='#163650';blue='#216582';gray='#526778';light='#D8E2E8';accent='#AC4929'
def start(h):
    global buf
    buf=[f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{h}" viewBox="0 0 960 {h}"><rect width="100%" height="100%" fill="white"/><g font-family="Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
def txt(x,y,s,c=ink,size=21,anchor='middle'):
    buf.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" text-anchor="{anchor}">{s}</text>')
def rect(x,y,w,h,c):
    buf.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')
def dot(x,y,c,open_=False):
    buf.append(f'<circle cx="{x}" cy="{y}" r="8" stroke="{c}" stroke-width="3" fill="{"white" if open_ else c}"/>')
def save(i):
    (out/f'fig{i}.svg').write_text('\n'.join(buf+['</g></svg>']),encoding='utf8')
start(394)
for j,n in enumerate(names):txt(232+159*j,34,n)
for i,k in enumerate(m):
    y=49+85*i
    txt(14,y+47,k,ink,21,'start')
    for j,h in enumerate(f):
        b=d[(d.model==k)&(d.discipline==h)].en
        x0=232+159*j
        rect(x0-78,y,156,82,ink if b.mean()==1 else blue if b.mean()>.9 else '#DCE9EF')
        c='white' if b.mean()>.9 else ink
        txt(x0,y+34,f'{b.mean():.1%}',c,24)
        txt(x0,y+65,f'{b.sum()}/{len(b)}',c,18)
save(1)
start(328)
txt(12,32,'A　各学科前三种期刊的条目占比',ink,22,'start')
txt(505,32,'B　获多个模型推荐的来源所占条目比例',ink,21,'start')
rect(483,10,1,300,light)
for i,h in enumerate(f):
    b=p[p.discipline_id==h];z=b.journal_key.value_counts().head(3).sum()
    y=78+i*51
    txt(12,y+7,names[i],ink,20,'start')
    rect(129,y-10,234,20,light);rect(129,y-10,234*z/len(b),20,blue)
    txt(456,y+7,f'{z/len(b):.1%}',ink,21,'end')
for i,z in enumerate(v):
    y=82+i*124
    txt(507,y,['论文','期刊'][i],ink,21,'start')
    txt(940,y,f'{z.sum()}/113   {z.mean():.1%}',ink,21,'end')
    rect(507,y+14,433,25,light);rect(507,y+14,433*z.mean(),25,blue)
save(2)
start(356)
for i,k in enumerate(['模型','默认提示','英文题名占比','多元提示']):txt([63,213,536,875][i],31,k)
for j in range(5):
    rect(298+j*119,51,1,246,light);txt(298+j*119,329,f'{25*j}%',gray,18)
for i,k in enumerate(m):
    y=78+64*i
    txt(9,y+7,k,ink,21,'start')
    b=t[t.model==k].groupby('arm').en.mean()
    l,u=298+476*b.A,298+476*b.B
    rect(l,y-2,u-l,4,gray);dot(l,y,blue,True);dot(u,y,accent)
    txt(213,y+7,f'{b.A:.1%}',blue);txt(875,y+7,f'{b.B:.1%}',accent)
save(3)
start(301)
txt(12,30,'分析样本',ink,21,'start');txt(452,30,'中国大陆标签获选比例');txt(809,30,'估计值与95%重抽样区间',ink,20)
for j in range(5):
    rect(254+j*99,49,2 if j==2 else 1,195,gray if j==2 else light)
    txt(254+j*99,277,f'{40+j*5}%',gray,18)
for i,b in enumerate(r.itertuples()):
    y=79+i*65
    txt(12,y+7,['主分析','补充解析','补齐任务'][i]+f'（{b.pairs}组）',ink,20,'start')
    l,z,u=[254+(v0-.4)*1980 for v0 in [b.lower,b.p,b.upper]]
    rect(l,y-2,u-l,4,blue);dot(z,y,blue)
    txt(810,y+7,f'{b.p:.1%}  [{b.lower:.1%}, {b.upper:.1%}]',ink,19)
save(4)

