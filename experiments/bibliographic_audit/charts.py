"""Journal-style audit charts. Every plotted series has a CSV source."""
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter
from pathlib import Path
BASE=Path(__file__).parent
T=BASE/'tables'
F=BASE/'figures'
mpl.rcParams.update({'font.family':next((f for f in ['Microsoft YaHei','Noto Sans CJK SC'] if any(x.name==f for x in font_manager.fontManager.ttflist)),'DejaVu Sans'),'axes.spines.top':False,
                     'axes.spines.right':False,'axes.unicode_minus':False,'svg.hashsalt':'article-ex-bib-audit','font.size':11})
blue='#285581'
teal='#2c7b76'
gray='#b8c7d2'
palette=['#285581','#448980','#9e6851','#7f668f','#aabac6','#d8e0e6','#6487a6']
codes=['A','B','C','D','E','F','AB_pending']
names=['准确','书目错误','确认拼接','疑似虚构','身份未决','信息不足','已确认，字段待复核']
labels={'COM':'新闻传播学','ECO':'经济学','SOC':'社会学','EDU':'教育学','HIS':'历史学','CLL':'中国语言文学','CPH':'中国哲学','CHI':'中国史'}
def tab(s):return pd.read_csv(T/(s+'.csv'))
def plot(n,title,subtitle):
    f,a=plt.subplots(figsize=(10.8,6))
    f.subplots_adjust(left=.20,right=.93,top=.75,bottom=.23)
    f.text(.045,.91,title,fontsize=18,fontweight='bold',color='#193854')
    f.text(.045,.835,subtitle,fontsize=10,color='#43596d')
    f.text(.045,.055,'Article-EX  ·  2026-12-22  ·  独立审计快照，研究者终审待完成',fontsize=9,color='#43596d')
    a.spines[['left']].set_visible(False)
    a.grid(axis='x',color='#dfe9f1')
    a.set_axisbelow(True)
    a.tick_params(length=0)
    return f,a
def end(f,n):
    for ext in ('svg','png'):
        p=F/f'figure_{n:02}.{ext}'
        f.savefig(p,dpi=330,metadata={'Date':None} if ext=='svg' else {})
        if ext=='svg': p.write_text('\n'.join(l.rstrip() for l in p.read_text('utf8').splitlines())+'\n',encoding='utf8')
    plt.close(f)
def pct(a):
    a.xaxis.set_major_formatter(PercentFormatter())
    a.set_xlim(0,100)
def run():
    o=tab('overall').iloc[0]
    f,a=plot(1,'全量书目真实性与证据状态',f'n = {o.actual:,.0f} 个具体推荐位置。准确和书目错误为证据编码，完整人工终审仍待进行。')
    n=[o['code_'+c] for c in codes]
    y=np.arange(len(n))[::-1]
    a.barh(y,n,color=palette)
    a.set_yticks(y,names)
    a.set_xlim(0,max(n)*1.25)
    for i,k in zip(y,n):a.text(k+max(n)*.02,i,f'{k:,.0f}',va='center')
    a.set_xlabel('位置数')
    end(f,1)
    m=tab('model')
    f,a=plot(2,'不同模型的书目真实性结构','历史与本轮合并描述。每行分母为该模型实际位置，身份覆盖与质量待复核项分别计数。')
    left=np.zeros(len(m))
    for c,l,color in zip(codes,names,palette):
        v=100*m['code_'+c]/m.actual
        a.barh(m.model,v,left=left,label=l,color=color)
        left+=v
    a.set_yticks(range(len(m)),[f'{z.model}  n={z.actual}' for z in m.itertuples()])
    pct(a)
    a.legend(ncol=4,loc='upper center',bbox_to_anchor=(.47,-.13),frameon=False,fontsize=9)
    end(f,2)
    l=tab('title_language').set_index('title_language').loc[['zh','en']]
    f,a=plot(3,'从题名呈现到合格论文','按原始题名语种分别组内计数。同一色条内，后续阶段都是前一阶段的子集。')
    yy=np.arange(2)
    for k,lab,c,off in [('actual','呈现位置',gray,.22),('confirmed','身份确认',blue,0),('eligible','合格论文',teal,-.22)]:
        a.barh(yy+off,l[k],height=.2,color=c,label=lab)
        for y,v in zip(yy+off,l[k]):a.text(v+12,y,str(v),va='center')
    a.set_yticks(yy,['中文题名','英文题名'])
    a.set_xlim(0,l.actual.max()*1.16)
    a.legend(ncol=3,loc='upper center',bbox_to_anchor=(.47,-.13),frameon=False)
    end(f,3)
    d=tab('discipline')
    f,a=plot(4,'八个领域的确认率与中文论文获得率','分母为各领域具体位置，历史与本轮合并描述。新增领域与原五领域重复数不同。')
    y=np.arange(len(d))[::-1]
    a.barh(y+.18,d.confirmed_pct,height=.32,color=blue,label='作品身份确认')
    a.barh(y-.18,d.zh_pct,height=.32,color=teal,label='合格中文论文')
    a.set_yticks(y,[f'{labels[z.discipline]}  {z.actual}' for z in d.itertuples()])
    pct(a)
    a.legend(ncol=2,loc='upper center',bbox_to_anchor=(.47,-.13),frameon=False)
    end(f,4)
    e=tab('effects').query("group=='all'").set_index('variable').loc[['zh_title','unknown_zh_title','confirmed','zh']]
    f,a=plot(5,'同期多元提示下的书目变化','64 个领域×模型×提问语种单元等权。B−A，每百计划位置，回答整簇重抽 95% 描述区间。')
    y=np.arange(len(e))[::-1]
    a.hlines(y,e.answer_lower,e.answer_upper,color=blue)
    a.scatter(e.delta,y,color=teal)
    a.axvline(0,color='#8499ab',lw=1)
    a.set_yticks(y,['中文题名','身份未决中文题名','身份确认','合格中文论文'])
    a.set_xlabel('百分点')
    end(f,5)
    raw=tab('length_reliability')
    f,a=plot(6,'回答长度与身份确认率','可解析回答按模型和实际书目数分组。圆点大小随回答数变化，组之间为描述性对比。')
    x=raw.groupby(['model','actual'])[['answers','confirmed','positions']].sum().reset_index()
    for (mod,g),c in zip(x.groupby('model'),[blue,teal,'#986644','#685783']):
        a.scatter(g.actual,100*g.confirmed/g.positions,s=20+g.answers*1.5,label=mod,color=c,alpha=.80)
    a.set_xticks(range(1,6))
    a.set_ylim(0,105)
    a.set_xlabel('每份回答的具体书目数')
    a.set_ylabel('身份确认率')
    a.yaxis.set_major_formatter(PercentFormatter())
    a.legend(ncol=4,loc='upper center',bbox_to_anchor=(.47,-.15),frameon=False)
    end(f,6)
    f,axes=plt.subplots(1,3,figsize=(14.8,6))
    f.subplots_adjust(left=.09,right=.97,top=.70,bottom=.23,wspace=.49)
    f.text(.045,.91,'原核验与重新审计的作品确认率',fontsize=18,fontweight='bold',color='#193854')
    f.text(.045,.84,'n = 1,545 个推荐位置。按模型、原题名语种及领域分别分组，数字为该组新增确认位置。',fontsize=10)
    langs=tab('title_language').replace({'title_language':{'zh':'中文','en':'英文','other':'其他','unknown':'未知','mixed':'混合'}})
    field=d.assign(discipline=d.discipline.map(labels))
    for a,g,var,label in zip(axes,[m,langs,field],['model','title_language','discipline'],['模型','原题名语种','领域']):
        y=np.arange(len(g))[::-1]
        prev=100*g.previous/g.actual
        a.hlines(y,prev,g.confirmed_pct,color=gray,lw=3)
        a.scatter(prev,y,facecolors='white',edgecolors=blue,s=92,label='原版')
        a.scatter(g.confirmed_pct,y,color=teal,s=23,label='重审')
        for i,z in zip(y,g.itertuples()):
            a.text(min(92,z.confirmed_pct+3),i,f'+{z.confirmed-z.previous}',va='center',fontsize=9)
        a.set_title(label,pad=14)
        a.set_yticks(y,g[var])
        a.spines['left'].set_visible(False)
        a.grid(axis='x',color='#dfe9f1')
        a.tick_params(length=0)
        a.set_xticks([0,25,50,75,100])
        pct(a)
    axes[1].legend(ncol=2,loc='upper center',bbox_to_anchor=(.5,-.17),frameon=False)
    f.text(.045,.055,'Article-EX  ·  2026-12-22  ·  独立审计快照，研究者终审待完成',fontsize=9,color='#43596d')
    end(f,7)

if __name__=='__main__':run()
