"""Separate diagnostic evidence, never promote broken answers into the main sample."""
from .stats import *
import re,json
from .lookup import old,root
from .review import title_lang,sim
from .run import u
def inspect():
    partial=[]
    for j in answers:
        if j['status']!='parse_failure':continue
        path=(old if j['arm']=='H' else root)/'raw'/(j['job_id']+'.json')
        raw=u.read(path)
        t=raw.get('text','')
        match=list(re.finditer(r'"references"\s*:\s*\[',t))
        titles=[]
        if len(match)==1:
            off=match[0].end()
            for _ in range(5):
                rest=t[off:].lstrip(' \n\t\r,')
                try:x,n=json.JSONDecoder().raw_decode(rest)
                except ValueError:break
                if not isinstance(x,dict):break
                if x.get('title') and str(x['title']).lower()!='null':titles.append(x['title'])
                off=len(t)-len(rest)+n
        partial.append(dict(job_id=j['job_id'],arm=j['arm'],model=j['model'],reason=j['reason'],finish=raw.get('finish_reason'),arrays=len(match),complete_prefix=len(titles),zh_prefix=sum(title_lang(t)=='zh' for t in titles),titles=json.dumps(titles,ensure_ascii=False)))
    emit('invalid_audit',partial)
def extra():
    partial=readcsv(tb/'invalid_audit.csv')
    diag=[]
    for g,js in groups(['arm']):
        v=summarized(js)
        s=[x for j in js for x in slots[j['job_id']]]
        r=[x for x in partial if x['arm']==g['arm']]
        strict=[x for x in s if ok(x) and sim(x['title'],x['canonical_title'])>=.94 and '三人谈' not in x['title']]
        titles=[x for x in s if x['presented_title_language']=='zh']
        diag.append(dict(**g,strict_n=len(strict),strict_zh=sum(map(cn,strict)),strict_en=sum(x['verified_publication_language']=='en' for x in strict),plus_prefix_titles=len(s)+sum(int(x['complete_prefix']) for x in r),plus_prefix_zh=len(titles)+sum(int(x['zh_prefix']) for x in r),zh_title_eligible=sum(map(ok,titles)),zh_title_verified_zh=sum(map(cn,titles)),zh_title_unconfirmed=sum(not x['status'].startswith('verified') for x in titles),zh_title_unconfirmed_language=sum(ok(x) and x['verified_publication_language']=='unknown' for x in titles),zh_min=v['zh_actual'],zh_max=v['zh_upper'],en_min=v['en_actual'],en_max=v['en_upper']))
    emit('sensitivity',diag)
    emit('answer_level',[dict(job_id=j['job_id'],**summarized([j])) for j in answers])
    emit('before_after',[dict(slot=x['slot'],old=x['old_identity'],new=x['status'],old_eligibility=x['old_eligibility'],source=x['work_source'],old_language=x['old_language'],language=x['verified_publication_language'],review=x['review']) for x in positions if x['old_identity']])
    emit('design',[dict(**g,n=len(js),planned=5*len(js)) for g,js in groups(['arm','model','language','domain'])])
    emit('topic_model',[dict(**g,**summarized(js)) for g,js in groups(['arm','model','domain'])])
    emit('region_languages',[dict(**g,lang=l,region=r,n=n) for g,js in groups(['arm']) for (l,r),n in Counter((x['verified_publication_language'],x['region']) for j in js for x in slots[j['job_id']] if ok(x)).items()])
    emit('bridge',[dict(model=f,valid_pp=rate(a['valid'],a['tasks'])-rate(h['valid'],h['tasks']),title_pp=a['zh_title_pct']-h['zh_title_pct'],n_a=a['actual'],n_h=h['actual']) for f in sorted(set(j['model'] for j in answers)) for h,a in [[summarized([j for j in answers if j['model']==f and j['arm']==t and j['domain'] in list(domains)[:5]]) for t in ['H','A']]]])
    emit('leave_alias_cell_out',[dict(contrast='B-A',**pd.read_csv(tb/'contrasts.csv').query("contrast=='B-A' and not (model=='GPT' and language=='zh' and domain=='SOC')")[metrics].mean().to_dict())])
if __name__=='__main__':
    if (root/'raw').exists() and (old/'raw').exists():inspect()
    extra()
