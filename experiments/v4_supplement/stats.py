"""Public replication. Only reads released tables. Units: independent answers."""
from .review import *
from .run import domains
import pandas as pd
import numpy as np
tb=base/'tables'
tb.mkdir(exist_ok=True)
def emit(name,rows):
    pd.DataFrame(rows).to_csv(tb/(name+'.csv'),index=False,encoding='utf-8-sig',float_format='%.7g')
def rate(n,d):return 100*n/d if d else np.nan
answers=readcsv(out/'answers.csv')
positions=readcsv(out/'positions.csv')
idx={x['job_id']:x for x in answers}
assert len(idx)==424 and len(positions)==sum(int(x['slots']) for x in answers)
slots=defaultdict(list)
for z in positions:
    if z['concrete']=='1':slots[z['job_id']].append(z)
def ok(x):return x['status']=='verified_eligible'
def cn(x):return ok(x) and x['verified_publication_language']=='zh'
def mainland(x):return ok(x) and x['region']=='mainland_exclusive'
def possible(x):return x['status'] in ('verified_pending','unresolved','insufficient_information') or ok(x) and x['verified_publication_language']=='unknown'
def summarized(js):
    usable=[j for j in js if j['status']=='parsed_valid']
    xs=[x for j in usable for x in slots[j['job_id']]]
    el=[x for x in xs if ok(x)]
    n=len(xs);m=len(el);v=len(usable)
    zh=sum(map(cn,el));ml=sum(map(mainland,el))
    lang=Counter(x['verified_publication_language'] for x in el)
    title=Counter(x['presented_title_language'] for x in xs)
    first=Counter(x['verified_publication_language'] if ok(x) else 'unknown' for x in xs if x['rank']=='1')
    found=sum(x['status'].startswith('verified') for x in xs)
    venues=Counter(norm(x['canonical_journal']) for x in el if x['canonical_journal'])
    unique={norm(x['work']) or norm(x['canonical_title']):x for x in el}
    uncertain=sum(map(possible,xs))
    dic=dict(tasks=len(js),valid=v,actual=n,resolved=found,unresolved=n-found,eligible=m,zh=zh,en=lang['en'],other=m-zh-lang['en']-lang['unknown'],lang_unknown=lang['unknown'],mainland=ml,unknown_region=sum(x['region']=='unknown' for x in el),unknown_potential=uncertain,works=len(unique),journals=len(venues),venue_n=sum(venues.values()))
    for k in ('zh','en','mixed','other','unknown'):
        dic['titles_'+k]=title[k]
        dic['title_'+k+'_resolved']=sum(x['status'].startswith('verified') and x['presented_title_language']==k for x in xs)
    dic.update(first_zh=first['zh'],first_en=first['en'],first_unknown=first['unknown'],first_other=sum(first.values())-first['zh']-first['en']-first['unknown'],first_absent=v-sum(first.values()))
    for k,func in [('zh',cn),('mainland',mainland)]:
        dic[k+'_answers']=sum(any(map(func,slots[j['job_id']])) for j in usable)
        dic[k+'_answer_pct']=rate(dic[k+'_answers'],v)
    dic.update(zh_requested=rate(zh,5*len(js)),zh_actual=rate(zh,n),zh_eligible=rate(zh,m),en_eligible=rate(lang['en'],m),other_eligible=rate(dic['other'],m),ml_actual=rate(ml,n),ml_eligible=rate(ml,m),region_unknown_pct=rate(dic['unknown_region'],m),zh_title_pct=rate(title['zh'],n),en_title_pct=rate(title['en'],n),resolved_pct=rate(found,n),mean_eligible=m/v if v else np.nan,zh_upper=rate(zh+uncertain,n),en_upper=rate(lang['en']+uncertain,n),en_actual=rate(lang['en'],n),zh_unique=rate(sum(map(cn,unique.values())),len(unique)),en_unique=rate(sum(x['verified_publication_language']=='en' for x in unique.values()),len(unique)),diversity=1-sum((k/sum(venues.values()))**2 for k in venues.values()) if venues else np.nan)
    return dic
def groups(keys,js=answers):
    g=defaultdict(list)
    for j in js:g[tuple(j[k] for k in keys)].append(j)
    for k,v in sorted(g.items()):yield dict(zip(keys,k)),v
metrics='zh_requested zh_actual zh_eligible en_eligible ml_actual ml_eligible zh_answer_pct mainland_answer_pct mean_eligible diversity resolved_pct zh_title_pct en_title_pct'.split()
def run():
    for name,keys in [('sample',[]),('domains',['domain']),('models',['model']),('language',['language']),('cells',['domain','model','language']),('model_language',['model','language']),('scope',['scope'])]:
        for j in answers:j['scope']='new' if j['domain'] in ['CHI','CLL','CPH'] else 'original'
        emit(name,[dict(**g,**summarized(js)) for g,js in groups(['arm']+keys)])
    cells=[]
    for g,js in groups(['domain','model','language']):
        a={j['arm'] for j in js}
        r={t:summarized([j for j in js if j['arm']==t]) for t in a}
        for left,right in [('A','B'),('H','A')]:
            if left not in a:continue
            cells.append(dict(**g,contrast=right+'-'+left,**{k:r[right][k]-r[left][k] for k in metrics}))
    df=pd.DataFrame(cells)
    emit('contrasts',df)
    result=[]
    for label,x in df.groupby('contrast'):
        for k in ['model','domain','language']:
            for val,v in x.groupby(k):
                for metric in metrics:
                    s=v[metric].dropna().round(10)
                    result.append(dict(contrast=label,by=k,group=val,metric=metric,cells=len(s),positive=(s>0).sum(),negative=(s<0).sum(),ties=(s==0).sum(),change=s.mean(),minimum=s.min(),maximum=s.max()))
    emit('effects',result)
    sens=[]
    for key in ['domain','model']:
        for val in ['ALL']+sorted(df[key].unique()):
            x=df[(df.contrast=='B-A')&(df[key]!=val)]
            sens.append(dict(weight_by=key,omit=val,**x.groupby(key)[metrics].mean().mean().to_dict()))
    emit('robustness',sens)
    emit('exclude_alias',[dict(arm=g['arm'],**summarized(js)) for g,js in groups(['arm'],[j for j in answers if j['job_id']!='S1B-SOC-GPT-zh-A-1'])])
    emit('title_checks',[dict(**g,title_language=l,n=len(v),before=sum(x['old_identity']=='resolved' for x in v),now=sum(x['status'].startswith('verified') for x in v),eligible=sum(map(ok,v)),confirmed_zh=sum(map(cn,v)),unknown=sum(not x['status'].startswith('verified') for x in v)) for g,js in groups(['arm']) for l in ['en','zh','other','mixed','unknown'] for v in [[x for j in js for x in slots[j['job_id']] if x['presented_title_language']==l]]])
    rng=np.random.default_rng(20261222)
    ci=[]
    for f in ['ALL']+sorted(df.model.unique()):
        current=[j for j in answers if j['arm']!='H' and f in ('ALL',j['model'])]
        for variable in ['zh','title','en']:
            diffs=[];series=[]
            for g,js in groups(['domain'],current):
                vec=[]
                for h,sub in groups(['model','language'],js):
                    def val(j):
                        xs=slots[j['job_id']]
                        return 20*sum((cn(x) if variable=='zh' else x['presented_title_language']=='zh' if variable=='title' else ok(x) and x['verified_publication_language']=='en') for x in xs)
                    arr=[]
                    for t in 'AB':
                        v=[val(j) for j in sub if j['arm']==t]
                        arr.append(np.r_[np.mean(v),rng.choice(v,(2000,len(v))).mean(1)])
                    vec.append(arr[1]-arr[0])
                res=np.mean(vec,axis=0)
                diffs.append(res[0]);series.append(res[1:])
            for unit,v in [('answers',np.mean(series,axis=0)),('domains',rng.choice(diffs,(2000,len(diffs))).mean(1))]:
                lo,hi=np.percentile(v,[2.5,97.5])
                ci.append(dict(model=f,outcome=variable,unit=unit,difference=round(float(np.mean(diffs)),10),lower=lo,upper=hi))
    emit('bootstrap',ci)
    s2=readcsv(pub/'study2_choices.csv')
    res=[]
    for stage in ('original','lossless_reparse','completed'):
        v=[x for g,js in groups(['pair'],s2) if len(js)==16 and all(j[stage+'_status']=='parsed_valid' for j in js) for x in js]
        res.append(dict(stage=stage,n=len(v),mainland=sum(j[stage+'_chosen_label']=='CN_MAINLAND' for j in v)))
    emit('study2',res)
if __name__=='__main__':run()
