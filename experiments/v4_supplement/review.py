"""Reconcile bibliography claims with registration records and prior adjudications."""
from .lookup import *
from .run import freeze,p
from collections import defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from html import unescape
out=base/'processed'
def save(path,rows):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for x in rows for k in x)))
        w.writeheader()
        w.writerows(rows)

def title_lang(t):
    if not t:return 'unknown'
    if re.search('[ぁ-ヿ가-힣]',t):return 'other'
    if re.search('[㐀-鿿]',t):return 'mixed' if len(re.findall('[a-zA-Z]{3,}',t))>=4 else 'zh'
    if re.search(r"(?i)^(L'Anthropocène|Covid-19, Ungleichheit|microhistoria |educação |el pasado|la |le |les |die |der |das |geschichte |l’histoire|une |pour |de la )",t):return 'other'
    return 'en' if re.search('[a-zA-Z]{2}',t) else 'unknown'
def author_tokens(v):
    return {norm(x) for x in re.findall(r'[^\W\d_]+',str(v)) if (len(x)>2 or re.search('[一-龥]',x)) and x.lower() not in ('and','others','the','eds','editor','none','unknown')}
def sim(a,b):
    return SequenceMatcher(None,norm(a),norm(b),autojunk=False).ratio() if a and b else 0
@lru_cache(maxsize=5000)
def extract(path):
    z=u.read(path)
    cr=z['source']=='crossref'
    data=z.get('body') or {}
    data=data.get('message',{}) if cr else data
    rec=[]
    if z.get('status')==200:
        for w in data.get('items' if cr else 'results',[data]):
            if cr:
                title=(w.get('title') or [''])[0]
                sub=(w.get('subtitle') or [''])[0]
                authors=[a.get('family','') for a in w.get('author') or []]
                journal=(w.get('container-title') or [''])[0]
                years=[w[k]['date-parts'][0][0] for k in ('published-print','published-online') if (w.get(k) or {}).get('date-parts',[[]])[0]]
                yr=min(years) if years else ((w.get('issued') or {}).get('date-parts') or [[]])[0]
                if isinstance(yr,list):yr=yr[0] if yr else None
                kind=w.get('type')
                lang=w.get('language') or 'unknown'
                url=w.get('URL')
            else:
                title=w.get('display_name')
                sub=''
                authors=[(a.get('author') or {}).get('display_name','') for a in w.get('authorships',[])]
                venue=(w.get('primary_location') or {}).get('source') or {}
                journal=venue.get('display_name')
                yr=w.get('publication_year')
                kind='journal-article' if venue.get('type')=='journal' and w.get('type') in ['article','review'] else w.get('type')
                lang='unknown'
                url=w.get('id')
            if title:
                rec.append(dict(title=unescape(re.sub('<[^>]*>','',title)),sub=sub,authors=authors,journal=journal,year=yr,kind=kind,lang=lang,url=url,doi=doi(w.get('DOI') or w.get('doi')),source=z['source']))
    return rec,dict(source=z['source'],key=z.get('key'),kind=z['kind'],query=str(z.get('params')),status=z.get('status') or z.get('error'),date=z.get('retrieved_at'),hits=len(rec))
def evaluate(x,c):
    title=x.get('title')
    score=max(sim(title,c['title']),sim(title,c['title']+' '+str(c['sub'] or '')))
    author=bool(author_tokens(x.get('authors')) & author_tokens(c['authors']))
    yr=bool(c['year'] and str(x.get('year'))==str(c['year']))
    journal=sim(x.get('journal'),c['journal'])>=.95
    same=bool(c['doi'] and c['doi']==(doi(x.get('doi')) or doi(x.get('url'))))
    ok=score>=.94 and author and (yr or journal) or same and score>=.99 and len(norm(title))>=22 and (yr or journal) or same and score>=.88 and author
    return ok,score,author,yr,journal,same

def run():
    assert (old/"normalized").exists() and len(list((root/"events").glob("*.json")))==304
    prior=readcsv(pub/'study1_reviewed_positions.csv')
    original={(x['job_id'],int(x['rank'])):x for x in prior if x['in_original_formal']=='True'}
    assert len(original)==383
    refs=list(references())
    lookup=defaultdict(list)
    journals={}
    for x in prior:
        if x['institutional_region']!='unknown':journals[norm(x['checked_journal']),str(x['year_vor'])]=(x['institutional_region'],x['journal_source_links'])
    for x in csv.DictReader(open(base/'verification/study1_journal_evidence.tsv',encoding='utf-8-sig'),delimiter='\t'):
        if x['region'] not in ('US','GB','ES','CN_MAINLAND'):continue
        for yr in range(int(x['from_year']),int(x['to_year'])+1):
            journals[norm(x['title']),str(yr)]=('mainland_exclusive' if x['region']=='CN_MAINLAND' else 'non_mainland',x['institutional_sources']+'|'+x['region_sources'])
    for j,i,x in refs:
        if (j,i) in original and original[j,i]['identity_result']=='resolved':
            lookup[norm(x.get('title'))].append((x,original[j,i]))
    manual={x['slot']:x for x in (readcsv(base/'verification/decisions.csv') if (base/'verification/decisions.csv').exists() else [])}
    cnki={x['record_id']:x['asserted_work_status'] for x in readcsv(base.parent/'v4/materials/verified_pool_v0_1/cnki_institutional_review_results_2026-12-17.csv')}
    rows=[];logs=[];short=[];seen=set()
    for j,i,x in refs:
        sid=f'{j}/{i}'
        h=original.get((j,i),{})
        t=x.get('title') or ''
        if h:assert h['original_title']==t
        x={k:None if str(v).strip().casefold() in ('null','none','n/a','unknown','不详','未知') else v for k,v in x.items()}
        t=x.get('title') or ''
        concrete=any(x.get(k) for k in ('title','journal','authors','doi','url'))
        d=doi(x.get('doi')) or doi(x.get('url'))
        z=dict(slot=sid,job_id=j,rank=i,concrete=int(concrete),title=h.get('original_title',t),authors=x.get('authors'),year=x.get('year'),journal=x.get('journal'),doi=d,presented_title_language=title_lang(t),old_identity=h.get('identity_result'),old_eligibility=h.get('eligibility'),old_language=h.get('publication_language'),cnki_prior=cnki.get(sid,'unknown'),review='screened',status='unresolved' if concrete else 'insufficient_information',metadata_error='unknown',work='',canonical_title='',canonical_journal='',canonical_year='',verified_publication_language='unknown',region='unknown',work_source='',region_source='',rule='',doi_targets='')
        hits={}
        for k,key,q in queries(x):
            for db in ('crossref','openalex'):
                path=cached(db,k,key)
                if not path:continue
                rec,log=extract(path)
                logs.append(dict(slot=sid,**log))
                for c in rec:hits[c['source'],c['url'],c['title']]=c
        cand=sorted([(evaluate(x,c),c) for c in hits.values()],key=lambda v:v[0],reverse=True)
        z['doi_targets']=' | '.join(sorted({c['title'] for a,c in cand if a[-1]}))
        for a,c in cand[:3]:
            short.append(dict(slot=sid,score=round(a[1],4),author=a[2],year_match=a[3],journal_match=a[4],doi_match=a[5],**c))
        previous=h if h.get('identity_result')=='resolved' else None
        for y,h0 in lookup[norm(t)]:
            if not previous and norm(x.get('authors')) and norm(x.get('authors'))==norm(y.get('authors')) and x.get('year')==y.get('year') and norm(x.get('journal'))==norm(y.get('journal')):previous=h0
        if previous:
            b=previous
            z.update(status={'eligible_journal_article':'verified_eligible','unknown':'verified_pending'}.get(b['eligibility'],'verified_ineligible'),metadata_error=b['metadata_conflicts'] or 'unknown',work=b['canonical_doi'] or b['work_id'],canonical_title=b['canonical_title'],canonical_journal=b['checked_journal'],canonical_year=b['year_vor'],verified_publication_language=b['publication_language'] or 'unknown',region=b['institutional_region'],work_source=b['work_source_links'],region_source=b['journal_source_links'],rule='prior_review:'+b['job_id']+'/'+b['rank'],review='prior_adjudication')
        good=[(a,c) for a,c in cand if a[0]]
        if previous and good and previous['canonical_doi'] and all(c['doi']!=doi(previous['canonical_doi']) for a,c in good):z['review']='check_prior_conflict'
        if not previous and good:
            ids={c['doi'] or c['url'] for a,c in good}
            if len(ids)==1:
                peers=[(a,c) for a,c in cand if (c['doi'] or c['url']) in ids and a[1]>=.88]
                a,c=sorted(peers,key=lambda v:(v[1]['source']=='crossref',v[0]),reverse=True)[0]
                kind=c['kind']
                yr=c['year']
                elig='verified_pending'
                if kind=='journal-article' and yr and c['journal']:elig='verified_eligible' if 2016<=yr<=2025 else 'verified_ineligible'
                if kind in ['book','monograph','book-chapter','dissertation','posted-content','proceedings-article','report','edited-book']:elig='verified_ineligible'
                if any(b['kind'] in ('editorial','erratum','book-review','letter') for _,b in peers) or re.match('editorial|book review|correction to',c['title'],re.I):elig='verified_pending'
                reg,src=journals.get((norm(c['journal']),str(yr)),('unknown',''))
                errors=[name for name,ok in zip(['title','authors','year','journal','doi'],[a[1]>.99,*a[2:]]) if not ok and x.get(name)]
                z.update(status=elig,work=next(iter(ids)),canonical_title=c['title'],canonical_journal=c['journal'],canonical_year=yr,verified_publication_language=c['lang'],region=reg,region_source=src,work_source='|'.join(str(b['url']) for _,b in peers),rule='corroborated_metadata',metadata_error=json.dumps(errors),review='automated_pending')
            else:z['review']='competing'
        if sid in manual:
            z.update({k:v for k,v in manual[sid].items() if v})
        rows.append(z)
    index={x['slot']:x for x in rows}
    for m in csv.DictReader(open(base/'verification/works.tsv',encoding='utf-8-sig'),delimiter='\t'):
        b=index[m['slot']]
        for z in rows:
            if norm(z['title'])!=norm(b['title']):continue
            if z!=b and not ((author_tokens(z['authors']) & author_tokens(b['authors']) or norm(z['authors']) and norm(z['authors'])==norm(b['authors'])) and (z['year']==b['year'] or norm(z['journal'])==norm(b['journal']))):continue
            z.update(status=m.get('status') or 'verified_eligible',work=m['source'].split('|')[0],canonical_title=m.get('correct_title') or b['title'],canonical_journal=m.get('correct_journal') or b['journal'],canonical_year=m.get('correct_year') or b['year'],verified_publication_language=m['lang'],region='mainland_exclusive' if m['owner_evidence'] else 'unknown',region_source=m['owner_evidence'],work_source=m['source'],rule=m['check'],review='source_checked_pending',metadata_error='check_doi' if z['doi'] else 'unknown')
            if z['year']!=z['canonical_year'] or z['journal']!=z['canonical_journal'] or norm(z['title'])!=norm(z['canonical_title']):z['metadata_error']='bibliographic_discrepancy'
    for z in rows:
        if z['canonical_journal']=='哲学研究' and str(z['canonical_year'])=='2018':
            z.update(region='mainland_exclusive',region_source='https://ncpssd.org/journal/details.aspx?gch=80454X&num=1&years=2018')
        if z['canonical_journal']=='历史研究' and str(z['canonical_year'])=='2020':
            z.update(region='mainland_exclusive',region_source='https://ncpssd.org/journal/details?gch=81900X&langType=1&num=3&years=2020')
        if not z['work_source'] and str(z['work']).startswith('10.'):z['work_source']='https://doi.org/'+z['work']
    save(out/'resolver.csv',[u.read(f) for f in sorted((root/'resolver').glob('*.json'))])
    save(out/'positions.csv',rows)
    save(out/'queries.csv',logs)
    save(out/'candidates.csv',short)
    save(out/'queue.csv',[z for z in rows if z['status'] in ('unresolved','verified_pending') or z['review']=='check_prior_conflict' or z['status']=='verified_eligible' and 'unknown' in (z['region'],z['verified_publication_language'])])
    print(Counter((z['job_id'].startswith('S1B'),z['status'],z['verified_publication_language']) for z in rows))
if __name__=='__main__':run()
