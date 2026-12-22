"""复算论文V4的可见性分布，运行环境 Python 3 + pandas。"""
from pathlib import Path
import pandas as pd
out=Path(__file__).resolve().parent
a=pd.read_csv(out.parents[2]/'experiments/bibliographic_audit/data/audit_results.csv')
assert len(a)==1545 and a.position_id.is_unique
a['area']=a.discipline.isin(['CLL','CHI','CPH']).map({True:'中国相关三领域',False:'原五学科'})
a['n']=1
a['eligible']=a.eligibility.eq('verified_eligible')
for lang in ('en','zh','other'):
    a['title_'+lang]=a.title_language.eq(lang)
for lang in ('en','zh','unknown'):
    a['paper_'+lang]=a.eligible & a.publication_language.eq(lang)
cols=['n','title_en','title_zh','title_other','eligible','paper_en','paper_zh','paper_unknown']
a['paper_other']=a.eligible & ~a.publication_language.isin(['zh','en','unknown'])
cols+=['paper_other']
def group(df,keys):
    return df.groupby(keys)[cols].sum().reset_index()
alltables=[]
for batch,df in [('分轮',a),('默认两轮',a[(a.arm!='B')&(a.area=='原五学科')]),('所有任务',a)]:
    for dim in [[],['model'],['discipline'],['prompt_language'],['model','discipline']]:
        keys=(['arm','area'] if batch=='分轮' else [])+dim
        table=group(df,keys) if keys else df[cols].sum().to_frame().T
        alltables.append(table.assign(batch=batch))
pd.concat(alltables,ignore_index=True).to_csv(out/'visibility.csv',index=False)
x=a[(a.arm!='B')&(a.area=='原五学科')]
m=group(x,['model','discipline'])
assert len(m)==20 and (m.title_en*2>m.n).all()
assert list(x[cols].sum()[:2])==[558,539]
assert (x.paper_en.sum(),x.eligible.sum())==(193,197)
# 每个单元格为按具体位置合并两轮默认任务后的英文题名数/全部题名数。
parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 318" width="880" height="318"><rect width="880" height="318" fill="white"/><g font-family="Arial, Microsoft YaHei, sans-serif" font-size="19" text-anchor="middle" fill="#16334c">']
for j,d in enumerate(['新闻传播学','经济学','社会学','教育学','历史学']):
    parts.append(f'<text x="{205+j*147}" y="32">{d}</text>')
for i,model in enumerate(['GPT','Claude','DeepSeek','Qwen']):
    y=48+i*66
    parts.append(f'<text x="65" y="{y+37}">{model}</text>')
    for j,disc in enumerate(['COM','ECO','SOC','EDU','HIS']):
        r=m[(m.model==model)&(m.discipline==disc)].iloc[0]
        u=205+j*147
        pct=r.title_en/r.n*100
        parts.append(f'<rect x="{u-71}" y="{y}" width="142" height="61" fill="#18537a" fill-opacity="{0.12+(pct-55)/60:.3f}"/><text x="{u}" y="{y+25}" fill="{"white" if pct>80 else "#16334c"}">{pct:.1f}%</text><text font-size="16" x="{u}" y="{y+48}" fill="{"white" if pct>80 else "#16334c"}">{r.title_en}/{r.n}</text>')
(out/'model_field.svg').write_text(''.join(parts)+'</g></svg>',encoding='utf-8')

