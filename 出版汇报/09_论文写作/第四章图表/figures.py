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
# RQ2：B 为多元提示，A 为默认提示。书目按请求聚合，空请求不参与书目构成。
from itertools import combinations
fields=['CHI','CLL','CPH','COM','ECO','EDU','HIS','SOC']
second=a[a.arm.isin(['A','B'])].copy()
second['ok']=second.eligibility.eq('verified_eligible')
second['pe']=second.ok & second.publication_language.eq('en')
cols=['discipline','model','prompt_language','arm']
lists=second.groupby(cols+['req']).agg(n=('en','size'),e=('en','sum'),ok=('ok','sum'),pe=('pe','sum')).reset_index()
assert len(second)==1179 and set(t.title_language)=={'en','zh'}
def entropy(x):
    return -sum(z*np.log(z) for z in (x,1-x) if z>0)
cnlists=lists[lists.discipline.isin(fields[:3])].copy()
cnlists['mix']=(cnlists.e>0)&(cnlists.e<cnlists.n)
cnlists['H']=(cnlists.e/cnlists.n).map(entropy)
for group in [['arm'],['discipline','arm']]:
    print(cnlists.groupby(group).agg(books=('n','size'),mixed=('mix','sum'),H=('H','mean')))
print('完整书目',cnlists[cnlists.n==5].groupby('arm').mix.agg(['sum','size']))
# 依次为领域、模型×提问语言、提示条件、条目计数。未获得条目的组合补零。
index=pd.MultiIndex.from_product([fields,sorted(m),['en','zh'],['A','B']],names=cols)
cells=lists.groupby(cols)[['n','e','ok','pe']].sum().reindex(index,fill_value=0).to_numpy().reshape(8,8,2,4)
assert cells[...,0].sum()==1179
def interaction(z,j=0):
    def change(x):
        y=x.sum(axis=-3)
        return np.diff(y[...,j+1]/y[...,j],axis=-1)[...,0]
    return 100*(change(z[...,:3,:,:])-change(z[...,3:,:,:]))
def gaps(z):
    assert (z[...,0]>0).all()
    share=z[...,1]/z[...,0]
    return 100*np.mean([abs(share[...,i,:]-share[...,j,:]) for i,j in combinations(range(8),2)],axis=0)
total=cells.sum(1)
print('领域间平均绝对差',gaps(total))
# 各领域内抽取8个比较单元，每个单元的两种提示和各次请求共同保留
weights=np.random.default_rng(20261223).multinomial(8,[.125]*8,size=(20000,8))
draws=np.einsum('bfs,fsak->bfak',weights,cells)
for j in (0,2):
    print('题名' if j==0 else '发表',interaction(total,j),np.percentile(interaction(draws,j),[2.5,97.5]))
print('领域间差异变化区间',np.percentile(np.diff(gaps(draws),axis=-1),[2.5,97.5]))
# 每百计划位置的中文题名和合格中文条目，64个单元等权
second['zh']=second.title_language.eq('zh')
counts=second.groupby(cols)[['zh','cn']].sum().reindex(index,fill_value=0).to_numpy().reshape(8,8,2,2)
slots=np.full((8,1,2,1),15)
slots[3:,:,0,:]=5
print('计划位置等权：行 A/B，列中文题名、合格中文论文',100*(counts/slots).mean((0,1)))
matched=cells[...,0].min(axis=2)>0
equal=np.divide(cells[...,1],cells[...,0],out=np.zeros_like(cells[...,1],dtype=float),where=cells[...,0]>0)
change=np.diff(equal,axis=2)[...,0]
print('完整配对单元数及等权交互',matched.sum(),100*(change[:3][matched[:3]].mean()-change[3:][matched[3:]].mean()))
gap_rows=[]
for model in m:
    j=2*sorted(m).index(model)
    sub=cells[:,j:j+2].sum(1)
    gap_rows.append(gaps(sub))
    print(model,'领域间差异',gaps(sub),'交互',interaction(sub),'剔除后交互',interaction(total-sub))
for j in [0,1]:
    print(['en','zh'][j],interaction(cells[:,j::2].sum(1)))
full=lists[lists.n==5].groupby(['discipline','arm'])[['n','e']].sum().reindex(pd.MultiIndex.from_product([fields,['A','B']])).to_numpy().reshape(8,2,2)
print('完整书目',gaps(full),interaction(full))
def concentration(frame):
    shares=frame.journal_key.value_counts(normalize=True)
    hhi=(shares**2).sum()
    return len(shares),hhi,1/hhi
for k in f+['all']:
    frame=p if k=='all' else p[p.discipline_id==k]
    print(k,concentration(frame),concentration(frame.drop_duplicates('work_id')))
# 书目按非空请求计数，两种提示之间不逐份配对
def profile(frame):
    return [int((frame.e==0).sum()),int(frame.mix.sum()),int((frame.e==frame.n).sum())]
groups=[cnlists,cnlists[cnlists.n==5]]
composition=np.array([[profile(g[g.arm==arm]) for arm in 'AB'] for g in groups])
assert composition.tolist()==[[[33,11,17],[0,19,42]],[[29,11,5],[0,18,28]]]
print('书目类型：纯中文、中英混合、纯英文',composition)
b=lists[lists.arm=='B']
assert len(b)==169 and b.e.min()>0 and (b.e==b.n).sum()==135
assert (b.n==5).sum()==139 and (b.e==5).sum()==106
assert a.req.nunique()==358
for label,frame in [('五学科默认',d),('五学科多元',second[second.discipline.isin(f)&(second.arm=='B')]),('三领域默认',t[t.arm=='A']),('三领域多元',t[t.arm=='B'])]:
    print(label,frame.groupby('model').eligibility.agg(['size',lambda z:z.eq('verified_eligible').sum()]))
# 沿用已归档的中文补核结论（仅更新身份，不改变纳入资格）。
review=pd.read_csv(root/'experiments/bibliographic_audit/manual_review/cn_followup_20261222/zh_position_review.csv')
confirmed=review.loc[review.followup_identity.eq('source_supported_L2'),'position_id']
check=a.assign(identified=a.audit_status.ne('E')|a.position_id.isin(confirmed),
               eligible=a.eligibility.eq('verified_eligible'))
check['unknown']=check.eligible & check.publication_language.eq('unknown')
assert check.identified.sum()==723 and check.eligible.sum()==610
tab=check[check.discipline.isin(fields[:3])].groupby(['arm','title_language']).agg(
    entries=('req','size'),identified=('identified','sum'),eligible=('eligible','sum'),unknown=('unknown','sum'))
assert tab.values.tolist()==[[66,37,31,6],[176,50,48,23],[205,58,46,10],[49,32,32,12]]
print('附表A2',tab)
print('附表A1合计',check.groupby('model').eligible.agg(['size','sum']))
# 28对领域分别等权，计算各类配对的差距缩小量占总缩小量的比例
ratios=total[:,:,1]/total[:,:,0]
pairs=list(combinations(range(8),2))
diffs=np.array([abs(ratios[i]-ratios[j])*100 for i,j in pairs])
part=np.array([int(i<3)+int(j<3) for i,j in pairs])
for k in range(3):
    z=diffs[part==k]
    print(['原五内部','跨组','新增三领域内部'][k],len(z),z.mean(0),'占总缩小量',np.diff(z).sum()/np.diff(diffs).sum())
assert np.allclose(diffs.mean(0),gaps(total))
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
start(460)
txt(14,32,'A　期刊集中程度',ink,22,'start')
txt(490,32,'B　实际与有效期刊数',ink,22,'start')
for x0,label in [(70,'学科'),(220,'前三刊占比'),(395,'HHI'),(570,'实际'),(720,'有效'),(867,'论文去重后有效')]:
    txt(x0,75,label,gray,19)
for i,k in enumerate(f+['all']):
    b=p if k=='all' else p[p.discipline_id==k]
    share=b.journal_key.value_counts().head(3).sum()/len(b)
    n,hhi,eff=concentration(b)
    after=concentration(b.drop_duplicates('work_id'))[2]
    y=112+39*i
    if i==5:rect(6,y-27,948,37,'#EAF1F5')
    txt(70,y,(names+['五学科合计'])[i],ink,20)
    rect(145,y-14,108,14,light);rect(145,y-14,108*share,14,blue)
    for x0,label in [(294,f'{share:.1%}'),(395,f'{hhi:.3f}'),(570,n),(720,f'{eff:.2f}'),(867,f'{after:.2f}')]:
        txt(x0,y,label,ink,20)
rect(458,8,1,281,light)
txt(14,352,'C　来自多个模型共同推荐的论文或期刊的条目占比',ink,21,'start')
for i,z in enumerate(v):
    y=390+i*43
    txt(15,y,['论文','期刊'][i],ink,20,'start')
    rect(94,y-16,630,17,light);rect(94,y-16,630*z.mean(),17,blue)
    txt(935,y,f'{z.sum()}/113   {z.mean():.1%}',ink,20,'end')
save(2)
start(696)
for x0,c,label in [(321,blue,'默认提示'),(528,accent,'多元提示')]:
    dot(x0,23,c,c==blue);txt(x0+19,30,label,c,20,'start')
for panel,title in enumerate(['A　中国相关三领域英文题名占比（%）','B　八领域间平均绝对差（百分点）']):
    left=panel*480
    txt(left+22,79,title,ink,21,'start')
    limit=[100,60][panel]
    for val in np.linspace(0,limit,5):
        x0=left+174+225*val/limit
        rect(x0,99,1,280,light);txt(x0,407,f'{val:.0f}',gray,17)
    for i,k in enumerate(m+['合计']):
        b=t if i==4 else t[t.model==k]
        ab=100*b.groupby('arm').en.mean().to_numpy() if not panel else (gap_rows+[gaps(total)])[i]
        y=125+56*i
        txt(left+9,y+7,k,ink,19,'start')
        l,u=left+174+225*ab/limit
        rect(min(l,u),y-1.5,abs(u-l),3,gray);dot(l,y,blue,True);dot(u,y,accent)
        txt(left+154,y+6,f'{ab[0]:.1f}',blue,18,'end')
        txt(left+465,y+6,f'{ab[1]:.1f}',accent,18,'end')
rect(479,55,1,356,light)
rect(10,426,940,1,light)
txt(19,462,'C　中国相关三领域的书目构成（段内为份数）',ink,22,'start')
for i,(label,color) in enumerate(zip(['纯中文题名','中英混合','纯英文题名'],[blue,'#DDDFDA',accent])):
    rect(482+i*155,444,18,18,color)
    txt(509+i*155,460,label,ink,18,'start')
for i,counts in enumerate(composition.reshape(4,3)):
    y=503+42*i+15*(i//2)
    txt(14,y+6,['全部书目','全部书目','完整五篇','完整五篇'][i],ink,18,'start')
    txt(109,y+6,['默认','多元'][i%2]+f'（{sum(counts)}份）',ink,18,'start')
    x0=258
    for j,num in enumerate(counts):
        width=680*num/sum(counts)
        rect(x0,y-16,width,32,[blue,'#DDDFDA',accent][j])
        if num:txt(x0+width/2,y+6,num,ink if j==1 else 'white',19)
        x0+=width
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
