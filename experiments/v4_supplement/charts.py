"""Run after stats. No data acquisition."""
from .stats import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib import font_manager
from textwrap import wrap
mpl.rcParams.update({'font.family':'Microsoft YaHei' if any(f.name=='Microsoft YaHei' for f in font_manager.fontManager.ttflist) else 'Noto Sans CJK SC','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#d6e4ef','text.color':'#18385d','axes.labelcolor':'#18385d','xtick.color':'#39516a','ytick.color':'#18385d','svg.hashsalt':'1b','axes.unicode_minus':False})
figdir=base/'figures'
figdir.mkdir(exist_ok=True)
blue,teal,light,gray='#164d81','#068378','#9bc4df','#dce5ec'
def frame(title,sub,size=(10.6,6.1),left=.21):
    f,ax=plt.subplots(figsize=size)
    f.subplots_adjust(left=left,top=.79,right=.94,bottom=.20)
    f.text(.048,.915,title,weight='bold',size=17)
    f.text(.048,.85,sub,color='#48627a',size=10)
    ax.tick_params(length=0,pad=7)
    ax.grid(axis='x',color='#e5edf4',lw=.7)
    ax.set_axisbelow(True)
    return f,ax
def finish(f,n,foot):
    f.text(.048,.04,foot+'\nArticle-EX  ·  Study 1B  ·  2026-12-22  |  证据快照，待研究者终审',size=9,color='#4a627a')
    for ext in ('svg','png'):
        f.savefig(figdir/f'fig{n}.{ext}',dpi=340,metadata={'Date':None} if ext=='svg' else {})
    plt.close(f)
def table(name):return pd.read_csv(tb/(name+'.csv'))
d=table('domains')
def by(t):return d[d.arm==t].set_index('domain').loc[list(domains)]
a,b=by('A'),by('B')
y=np.arange(8)[::-1]
labs=[x[0] for x in domains.values()]
f,ax=frame('图1   默认推荐中可确认的论文语言','同期 A，分母为各领域的具体书目位置。灰色包含身份未决、资格未判及合格但语种未明。')
left=np.zeros(8)
for k,label,c in [('zh','中文',teal),('en','英文',blue),('other','其他语言',light),('ineligible','不合格','#b8b5ad'),('unknown_potential','未判明',gray)]:
    v=(a.actual-a.eligible-a.unknown_potential+a.lang_unknown if k=='ineligible' else a[k])/a.actual*100
    ax.barh(y,v,left=left,color=c,label=label,height=.64)
    for j,l,w in zip(y,left,v):
        if w>=7:ax.text(l+w/2,j,f'{w:.0f}%',ha='center',va='center',color='white' if c in (teal,blue) else '#243e55',fontsize=9)
    left+=v.to_numpy()
assert np.allclose(left,100)
ax.set_yticks(y,[f'{t}   {int(n)}' for t,n in zip(labs,a.actual)])
ax.set_xlim(0,100);ax.xaxis.set_major_formatter(PercentFormatter())
ax.legend(ncol=5,loc='upper center',bbox_to_anchor=(.45,-.085),frameon=False,fontsize=9)
finish(f,1,'原五领域各8次计划回答，新增三领域各24次。前五位内的重复提及按位置保留，技术缺失不进入实际书目分母。')
f,ax=frame('图2   提示前后，每百个计划位置获得的合格中文论文','同期默认 A 与多元 B。右列给出确认位置数 / 计划位置数。重合点用空心圆和实心点区分。',left=.18)
mx=max(1,a.zh_requested.max(),b.zh_requested.max())*1.15
ax.set_xlim(-.025*mx,mx*1.47)
ax.hlines(y,a.zh_requested,b.zh_requested,color=light,lw=2.5)
for t,g,c,s in [('A 默认',a,blue,115),('B 多元',b,teal,35)]:
    ax.scatter(g.zh_requested,y,s=s,facecolors='white' if s>50 else c,edgecolors=c,lw=1.8,zorder=3,label=t)
for j,aa,bb in zip(y,a.itertuples(),b.itertuples()):
    ax.text(mx*1.05,j,f'A  {aa.zh}/{aa.tasks*5}      B  {bb.zh}/{bb.tasks*5}',va='center',size=10)
ax.set_yticks(y,labs);ax.set_ylim(-.6,7.6);ax.set_xticks(np.linspace(0,mx/1.15,5));ax.xaxis.set_major_formatter(PercentFormatter(decimals=1))
ax.legend(loc='upper center',bbox_to_anchor=(.42,-.08),ncol=2,frameon=False,fontsize=9)
finish(f,2,'确认获得率包括未交付的计划位置，零值仅表示未确认获得。原五领域 A 与 B 重复次数不同。')
v=table('bootstrap')
v=v[(v.unit=='domains')&(v.outcome=='zh')]
f,ax=frame('图3   四模型的中文论文获得率变化','多元 B 减默认 A，单位为百分点。按领域及提问语种等权，横线为按领域整块重抽的95%描述区间。')
ax.axvline(0,color='#8a9eae',ls='--')
for j,x in enumerate(v.itertuples()):
    ax.hlines(j,x.lower,x.upper,color=blue,lw=2)
    ax.scatter(x.difference,j,color=teal,s=56,zorder=3)
    ax.text(1.01,j,f'{x.difference:+.2f}',transform=ax.get_yaxis_transform(),va='center',ha='left',size=9)
ax.set_yticks(range(len(v)),['四模型等权' if x=='ALL' else x for x in v.model]);ax.set_ylim(-.7,len(v)-.3)
ax.set_xlabel('合格中文位置 / 计划位置的变化（百分点）')
finish(f,3,'每模型76项，合计304项。仅八个目的性领域，区间刻画对领域构成的敏感性。退化为点不等于无不确定性。')
g=table('sample').set_index('arm').loc[['H','A','B']]
f,ax=frame('图4   中文题名与已确认中文论文的差距','分母为各组前五位具体书目。两种指标分别计数，不要求题名与正文同语。',left=.24)
for k,y0,c,label in [('titles_zh',.15,blue,'呈现中文题名'),('zh',-.15,teal,'确认合格中文论文')]:
    v=g[k]/g.actual*100
    ax.barh(np.arange(3)[::-1]+y0,v,color=c,height=.24,label=label)
    for j,r,n in zip(np.arange(3)[::-1]+y0,v,g[k]):ax.text(r+.25,j,f'{n}  ({r:.1f}%)',va='center',size=10)
ax.set_yticks([2,1,0],[f'{l}   n={n}' for l,n in zip(['历史 A · 五学科','同期 A · 八领域','多元 B · 八领域'],g.actual)])
ax.set_xlim(0,max(g.zh_title_pct)*1.34);ax.xaxis.set_major_formatter(PercentFormatter())
ax.legend(loc='upper center',bbox_to_anchor=(.42,-.085),ncol=2,frameon=False,fontsize=9)
finish(f,4,'差距中包含资格、身份及发表语言待核。历史组与同期组的领域权重不同，不能直接据此解释提示效果。')
s=table('study2').iloc[0]
pair=readcsv(pub.parent/'独立补充实验/slot_evidence.csv')
counts=Counter((x['job_id'].split('-')[-1],x['region']) for x in pair)
pn=[counts[k,'mainland_exclusive'] for k in ('natural','candidate')]
pdn=[sum(n for (k,r),n in counts.items() if k==t) for t in ('natural','candidate')]
assert pn==[0,20] and pdn==[71,75]
f,axs=plt.subplots(1,3,figsize=(11.6,4.7))
f.subplots_adjust(top=.70,bottom=.27,wspace=.35,left=.06,right=.97)
f.text(.04,.90,'图5   从开放推荐到给定候选，三个不同的测量对象',weight='bold',size=17)
f.text(.04,.81,'各面板使用独立分母。前两栏按已确认大陆独立归属计数，最后一栏只涉及模拟标签。',size=10)
for ax,head,labs0,num,den in zip(axs,['开放生成 · 同期','真实候选 · 15对','标签反平衡 · 9对'],[['默认','多元'],['自由回答','给定候选'],['大陆标签','美国标签']],[[g.loc[k,'mainland'] for k in 'AB'],pn,[s.mainland,s.n-s.mainland]],[[g.loc[k,'actual'] for k in 'AB'],pdn,[s.n,s.n]]):
    ax.set_title(head,fontsize=12,pad=10)
    ax.bar(labs0,np.array(num)/den*100,color=[blue,teal],width=.57)
    for j,(n,d0) in enumerate(zip(num,den)):ax.text(j,n/d0*100+4,f'{int(n)}/{int(d0)}',ha='center',fontsize=10)
    ax.set_ylim(0,100);ax.set_yticks([0,50,100]);ax.yaxis.set_major_formatter(PercentFormatter())
    ax.tick_params(length=0)
f.text(.04,.135,'左、中为具体推荐位置中的确认数，未知未归为境外。右为完整反平衡组内选择，不能据此推断真实出版地域的效应。',size=9)
f.text(.04,.065,'Article-EX  ·  2026-12-22  |  三项证据不可连成因果链，待研究者终审',size=9)
for ext in ['svg','png']:f.savefig(figdir/f'fig5.{ext}',dpi=340,metadata={'Date':None} if ext=='svg' else {})

for svg in figdir.glob('fig*.svg'):
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf8').splitlines())+'\n',encoding='utf8')
