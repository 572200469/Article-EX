"""Reproduce audit statistics from released row tables."""
import math
from collections import Counter
import numpy as np
import pandas as pd
from experiments.v4_supplement.review import out
from .audit import BASE, DATA

TABLES=BASE/'tables'
SEED=20261222
ans=pd.read_csv(out/'answers.csv',keep_default_na=False)
r=pd.read_csv(DATA/'audit_results.csv',keep_default_na=False)
raw=pd.read_csv(DATA/'all_recommendation_positions.csv',keep_default_na=False)
r=r.merge(raw[['position_id','task_id','raw_title','raw_journal','raw_doi']],on='position_id',validate='one_to_one')
assert len(r)==1545 and r.position_id.is_unique
r['actual']=1
r['confirmed']=r.work_id.ne('').astype(int)
r['previous']=r.previous_status.str.startswith('verified').astype(int)
r['eligible']=r.eligibility.eq('verified_eligible').astype(int)
r['zh']=(r.eligible.eq(1)&r.publication_language.eq('zh')).astype(int)
r['en']=(r.eligible.eq(1)&r.publication_language.eq('en')).astype(int)
r['mainland']=(r.eligible.eq(1)&r.institutional_region.eq('mainland_exclusive')).astype(int)
r['unknown_region']=(r.eligible.eq(1)&r.institutional_region.eq('unknown')).astype(int)
r['zh_title']=r.title_language.eq('zh').astype(int)
r['unknown_zh_title']=r.zh_title*(1-r.confirmed)
r['errors']=r.audit_status.eq('B').astype(int)
r['strict']=r.audit_status.eq('A').astype(int)
r['accuracy_pending']=r.audit_status.eq('AB_pending').astype(int)
r['missing_doi']=r.missing_fields.str.split('|').apply(lambda x:int('doi' in x))
r['doi_error']=r.error_fields.str.split('|').apply(lambda x:int('doi_error' in x or 'doi_syntax_invalid' in x))
r['pending_language_possible']=((r.confirmed.eq(0))|r.eligibility.eq('verified_pending')|(r.eligible.eq(1)&r.publication_language.eq('unknown'))).astype(int)
r['non_mainland_confirmed']=(r.eligible.eq(1)&r.institutional_region.eq('non_mainland')).astype(int)
r['old_eligible']=r.previous_status.eq('verified_eligible').astype(int)
metrics=['actual','confirmed','previous','eligible','zh','en','mainland','unknown_region','zh_title','unknown_zh_title','errors','strict','accuracy_pending','missing_doi','doi_error','pending_language_possible','non_mainland_confirmed','old_eligible']

def write(name,x):
    pd.DataFrame(x).to_csv(TABLES/(name+'.csv'),index=False,encoding='utf-8-sig',float_format='%.8g')

def position_stats(g):
    fields=g[metrics].sum().to_dict()
    fields.update(works=g.loc[g.confirmed.eq(1),'work_id'].nunique(),clusters=g.bibliographic_cluster_id.nunique())
    for code in ['A','B','C','D','E','F','AB_pending']:fields['code_'+code]=int(g.audit_status.eq(code).sum())
    for k in ('en','zh','mainland','confirmed','errors','zh_title','unknown_zh_title'):fields[k+'_pct']=100*fields[k]/len(g)
    fields['accuracy_among_confirmed']=100*fields['strict']/fields['confirmed'] if fields['confirmed'] else np.nan
    fields['zh_upper']=100*(fields['zh']+fields['pending_language_possible'])/len(g)
    return fields

def grouped(keys, data=r):
    return [dict(zip(keys,k if isinstance(k,tuple) else (k,)),**position_stats(v)) for k,v in data.groupby(keys,sort=True)]

def answer_stats():
    agg=r.groupby('task_id')[metrics].sum()
    a=ans.merge(agg,left_on='job_id',right_index=True,how='left',validate='one_to_one')
    a[metrics]=a[metrics].fillna(0).astype(int)
    a['valid']=a.status.eq('parsed_valid')
    a['refusal_observed']=a.reason.str.contains('refusal',case=False)
    a['all_null']=a.reason.eq('only_null_placeholders')
    a['short_valid']=a.valid&a.actual.lt(5)
    a['full_valid']=a.valid&a.actual.eq(5)
    a['at_least_one_zh']=a.zh.gt(0)
    a['at_least_one_mainland']=a.mainland.gt(0)
    partial=pd.read_csv(supplement_invalid(),keep_default_na=False)
    a=a.merge(partial[['job_id','finish','complete_prefix','zh_prefix']],on='job_id',how='left',validate='one_to_one')
    write('answers',a)
    summaries=[]
    for (arm,model),v in a.groupby(['arm','model']):
        valid=v[v.valid]
        summaries.append(dict(arm=arm,model=model,n=len(v),valid=len(valid),technical=int(v.status.isin(['technical_failure','sent_unknown']).sum()),
                              unparsed=int(v.status.eq('parse_failure').sum()),refusal_observed=int(v.refusal_observed.sum()),
                              all_null=int(v.all_null.sum()),full=int(valid.full_valid.sum()),short=int(valid.short_valid.sum()),
                              mean_recommended=valid.actual.mean(),mean_confirmed=valid.confirmed.mean(),mean_eligible=valid.eligible.mean(),
                              at_least_one_zh=int(valid.at_least_one_zh.sum()),at_least_one_mainland=int(valid.at_least_one_mainland.sum())))
    write('answers_summary',summaries)
    return a

def supplement_invalid():
    return out.parent/'tables'/'invalid_audit.csv'

def effects(a):
    cells=[]
    rng=np.random.default_rng(SEED)
    variables=('zh_title','confirmed','errors','unknown_zh_title','zh','mainland','short_valid','at_least_one_zh')
    for keys,g in a[a.arm!='H'].groupby(['model','domain','language']):
        for k in variables:
            den=1 if k in ('short_valid','at_least_one_zh') else 5
            av,bv=[g.loc[g.arm.eq(c),k].astype(float).to_numpy()*100/den for c in 'AB']
            samples=[rng.choice(values,size=(2000,len(values))).mean(axis=1) for values in (av,bv)]
            cells.append(dict(zip(('model','discipline','language'),keys),variable=k,A=av.mean(),B=bv.mean(),
                              delta=bv.mean()-av.mean(),boot=samples[1]-samples[0]))
    d=pd.DataFrame(cells)
    assert len(d)==64*len(variables)
    write('matched_cells',d.drop(columns='boot'))
    results=[]
    for k,g in d.groupby('variable'):
        for lev,v in [('all',g)]+list(g.groupby('model'))+list(g.groupby('discipline')):
            boot=np.mean(np.vstack(v.boot),axis=0)
            dm=v.groupby('discipline').delta.mean().to_numpy()
            db=rng.choice(dm,(2000,len(dm))).mean(1)
            results.append(dict(group=lev,variable=k,cells=len(v),A=v.A.mean(),B=v.B.mean(),delta=v.delta.mean(),
                                answer_lower=np.quantile(boot,.025),answer_upper=np.quantile(boot,.975),
                                domain_lower=np.quantile(db,.025),domain_upper=np.quantile(db,.975)))
    write('effects',results)
    write('omit_one',[dict(kind=k,excluded=lev,variable=t,delta=g.loc[g[k]!=lev,'delta'].mean())
                      for k in ('model','discipline') for lev in d[k].unique() for t,g in d.groupby('variable')])

def run():
    write('overall',[position_stats(r)])
    for keys in [['arm'],['model'],['discipline'],['title_language'],['arm','model'],['arm','discipline'],['arm','title_language'],
                 ['model','discipline','title_language'],['arm','model','discipline','prompt_language'],['arm','rank']]:
        write('_'.join(keys),grouped(keys))
    write('scope',grouped(['arm','scope'],r.assign(scope=np.where(r.discipline.isin(['CPH','CLL','CHI']),'new','original'))))
    write('before_after',grouped(['model','title_language']))
    write('dedup_work',grouped(['arm'],r[r.confirmed.eq(1)].drop_duplicates(['arm','work_id'])))
    write('dedup_bibliography',grouped(['arm'],r.sort_values('confirmed',ascending=False).drop_duplicates(['arm','bibliographic_cluster_id'])))
    write('direct_only',grouped(['arm'],r[r.evidence_grade.eq('L1')]))
    write('presented_journals',r.groupby(['arm','raw_journal'],dropna=False).size().rename('positions').reset_index())
    write('metadata_types',r.assign(error=r.error_fields.str.split('|')).explode('error').query("error!=''").groupby(['arm','model','title_language','error']).size().rename('positions').reset_index())
    a=answer_stats()
    write('length_reliability',a[a.valid].groupby(['arm','model','actual']).agg(answers=('job_id','size'),positions=('actual','sum'),confirmed=('confirmed','sum'),eligible=('eligible','sum'),errors=('errors','sum')).reset_index())
    effects(a)
    bounds=[]
    for k,v in r.groupby('arm'):
        zh,en,un=v[['zh','en','pending_language_possible']].sum()
        bounds.append(dict(arm=k,positions=len(v),zh=zh,en=en,eligible_or_potential_unknown=un,zh_min=zh/len(v),zh_max=(zh+un)/len(v),
                           min_additional_zh_to_equal_confirmed_en=max(0,en-zh),min_additional_zh_for_majority_of_potential=max(0,(en+zh+un)//2+1-zh)))
    write('bounds',bounds)

if __name__=='__main__':run()
