"""Build the independent audit from protected raw records and public evidence."""
import ast
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import re
from urllib.parse import unquote, urlsplit
from experiments.v4_supplement.review import (
    base as supplement, out, old, root, cached, extract, queries, readcsv,
    references, norm, sim, doi, save, u,
)
from pathlib import Path

BASE = Path(__file__).parent
DATA = BASE / 'data'
CACHE = root / 'independent_audit'
SNAPSHOT = '2026-12-22'
CORE = ('title', 'authors', 'year', 'journal', 'doi', 'url')

def ident(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:20]

def value(x):
    if x is None or str(x).strip().casefold() in {'null', 'none', '', 'n/a', 'unknown', '未知', '不详'}:
        return ''
    return x

def display(x):
    return json.dumps(x, ensure_ascii=False) if isinstance(x,(dict,list)) else x

def safeurl(v):
    v=str(v or '')
    try:
        p=urlsplit(v)
    except ValueError:
        return ''
    if p.scheme not in ('http','https') or p.username or p.password:
        return ''
    if re.search(r'(?i)(token|apikey|api_key|session|signature|auth|password|credential|code|cookie)=',p.query):
        return ''
    return v

def d_from(v):
    return doi(unquote(str(v or ''))).rstrip(']')

def titlekey(t):
    return norm(re.sub(r'\s*[†‡*⁎※]+\s*$', '', str(t or '')))

def year(v):
    m=re.search(r'\b(?:18|19|20)\d{2}\b',str(v or ''))
    return m[0] if m else ''

def people(v):
    if isinstance(v,str) and v.startswith('['):
        try:v=ast.literal_eval(v)
        except (ValueError,SyntaxError):pass
    if not isinstance(v,list):
        v=re.split(r';|；|、|，|,\s*|\s+and\s+|\s*&\s*',str(v or ''))
    return [str(x) for x in v if x]

def surname_matches(p,q):
    a,b=titlekey(p),titlekey(q)
    if not a or not b:return False
    if a==b:return True
    if re.search('[㐀-鿿]',str(p)+str(q)):return False
    p=' '.join(p.split(',',1)[::-1]) if ',' in p else p
    q=' '.join(q.split(',',1)[::-1]) if ',' in q else q
    words=lambda x: re.findall(r'[^\W\d_]+',str(x))
    ap,bp=words(p),words(q)
    if not ap or not bp:return False
    if len(ap)==1 or len(bp)==1:
        return min(len(a),len(b))>=3 and norm(ap[-1])==norm(bp[-1])
    return norm(ap[-1])==norm(bp[-1]) and norm(ap[0])[:1]==norm(bp[0])[:1] or a==norm(' '.join(bp[::-1]))

def author_proof(p,q):
    return any(surname_matches(a,b) for a in people(p) for b in people(q))

def erratum(t):
    return bool(re.search(r'(?i)\b(?:erratum|corrigendum|retraction|correction)\b|勘误|更正启事',str(t)))

def signals(x,c):
    xt,ct=titlekey(x['title']),titlekey(c['title'])
    ct_full=titlekey(str(c['title'])+' '+str(c.get('sub') or ''))
    a=author_proof(x['authors'],c['authors'])
    y=bool(year(x['year']) and year(x['year']) in {year(c.get('year')),year(c.get('volume_year'))})
    j=bool(x['journal'] and norm(x['journal'])==norm(c['journal']))
    d=bool(x['doi'] and x['doi']==c['doi'])
    t=bool(xt and xt in {ct,ct_full})
    score=max(sim(x['title'],c['title']),sim(x['title'],str(c['title'])+' '+str(c.get('sub') or '')))
    compatible=erratum(x['title'])==erratum(c['title'])
    distinctive=len(xt)>=18 or len(xt)>=8 and re.search('[㐀-鿿]',str(x['title']))
    reviewed_variant=bool(c.get('known_variant') and xt==titlekey(c['known_variant']) and d and a and j and y)
    return dict(title_exact=t,reviewed_variant=reviewed_variant,author_overlap=a,year_agrees=y,journal_agrees=j,doi_agrees=d,title_similarity=round(score,4),
                strong=bool(compatible and (reviewed_variant or distinctive and ((d and a and (t or score>=.96 and (j or y))) or (t and a and (y or j))))))

def chooser(x,candidates):
    eligible=[(signals(x,c),c) for c in candidates if signals(x,c)['strong']]
    if not eligible:return None,'none'
    ids={c['doi'] or c['url'] for s,c in eligible}
    anchored={c['doi'] for s,c in eligible if s['doi_agrees'] and s['title_exact'] and s['author_overlap']}
    if len(ids)>1 and len(anchored)!=1:return None,'competing'
    target=next(iter(anchored or ids))
    options=[(s,c) for s,c in eligible if (c['doi'] or c['url'])==target]
    return max(options,key=lambda z:(z[1]['source']=='publisher',z[1]['source']=='crossref',z[0]['title_exact'],len(people(z[1]['authors']))))[1],'unique'

def find_cache(db,k,key):
    if db=='crossref':
        p=CACHE/'query_cache'/db/(hashlib.sha256((k+'\x00'+key).encode()).hexdigest()+'.json')
        if p.exists():yield p
    p=cached(db,k,key)
    if p:yield p

def load_candidates(path):
    records,log=extract(path)
    records=[dict(c,title=' '.join(c['title'].split())) for c in records]
    doc=u.read(path)
    cr=doc.get('source')=='crossref'
    if cr and doc.get('status')==200:
        m=(doc.get('body') or {}).get('message',{})
        entries={(d_from(a.get('DOI')), a.get('URL')):a for a in m.get('items',[m])}
        enriched=[]
        for rec in records:
            a=entries.get((rec['doi'],rec['url']),{})
            print_year=year((a.get('published-print') or {}).get('date-parts'))
            issued=year((a.get('issued') or {}).get('date-parts'))
            au=[' '.join(filter(None,[n.get('given'),n.get('family'),n.get('name')])) for n in a.get('author',[])]
            enriched.append(dict(rec,volume_year=print_year or issued,authors=au or rec['authors']))
        return enriched,log
    return records,log

def frozen_sources():
    p=BASE/'verification'/'publishers.csv'
    return readcsv(p) if p.exists() else []

def metadata(x,c,traces,oldrow):
    if not c:return [], [], []
    errors=[]
    checked=[]
    pending=[]
    s=signals(x,c)
    if x['title']:
        if s['title_exact']:checked.append('title')
        elif s['reviewed_variant']:errors.append('title_error')
        else:pending.append('title_variant')
    if x['authors']:
        pa,pb=people(x['authors']),people(c['authors'])
        adjacent=len(pa)==len(pb) and bool(pa) and all(surname_matches(a,b) for a,b in zip(pa,pb))
        if adjacent:checked.append('authors')
        elif len(pb)>0 and not s['author_overlap']:errors.append('author_error')
        elif ';' in str(x['authors']) and len(pa)>1 and len(pb)>1 and not re.search(r'(?i)et al|等',str(x['authors'])):
            errors.append('author_error')
        else:pending.append('authors')
    if x['year']:
        if s['year_agrees']:checked.append('year')
        elif c.get('year') and abs(int(year(x['year']) or 0)-int(year(c['year']) or 0))>1 and year(x['year']):errors.append('year_error')
        else:pending.append('online_issue_year')
    if x['journal']:
        if s['journal_agrees']:checked.append('journal')
        else:pending.append('journal_alias_or_error')
    if x['doi']:
        if s['doi_agrees']:checked.append('doi')
        elif c['doi'] and any(t['doi']==x['doi'] and signals(x,t)['title_similarity']<.8 for t in traces):
            errors.append('doi_error')
        else:pending.append('doi')
    if x['url']:
        linkdoi=d_from(x['url'])
        if linkdoi and linkdoi==c['doi']:checked.append('url')
        elif linkdoi and c['doi'] and any(t['doi']==linkdoi and signals(x,t)['title_similarity']<.8 for t in traces):errors.append('url_error')
        elif x['url']!=c.get('url'):pending.append('url')
    if c.get('kind') in {'book','book-chapter','proceedings-article','posted-content','monograph','edited-book','dissertation'} and x['journal']:
        errors.append('publication_type_error')
    return errors,checked,pending

def main():
    previous={x['slot']:x for x in readcsv(out/'positions.csv') if x['concrete']=='1'}
    answers={x['job_id']:x for x in readcsv(out/'answers.csv')}
    pubs=frozen_sources()
    public_titles={norm(a['title']):a for a in map(json.loads,(supplement/'verification/public.ndjson').read_text('utf-8-sig').splitlines())}
    journal_evidence=list(__import__('csv').DictReader((supplement/'verification/study1_journal_evidence.tsv').open(encoding='utf-8-sig'),delimiter='\t'))
    records=[];raw=[];cc={};evidence={};coverage=[];changes=[]
    from functools import lru_cache
    read_cached=lru_cache(maxsize=16000)(load_candidates)
    for j,i,r in references():
        sid=f'{j}/{i}'
        if sid not in previous:continue
        z=previous[sid]
        ans=answers[j]
        exact={k:display(r.get(k)) for k in (*CORE,'reason')}
        if exact['url'] and not safeurl(exact['url']):exact['url']='[withheld URL]'
        x={k:value(r.get(k)) for k in CORE}
        x['url']=safeurl(x['url'])
        rawdoi=d_from(x['doi'])
        x['doi']=rawdoi if x['doi'] else d_from(x['url'])
        key=[titlekey(x['title']),norm(display(x['authors'])),year(x['year']),norm(x['journal']),x['doi'] or norm(r.get('doi'))]
        cid=ident(*key)
        row=dict(position_id=sid,experiment_id='Study1' if ans['arm']=='H' else 'Study1B',task_id=j,model=ans['model'],
                 model_version=ans['requested'],returned_model=ans['returned'],prompt_language=ans['language'],prompt_condition=ans['arm'],
                 discipline=ans['domain'],repeat_id=ans['repeat'],rank=i,bibliographic_cluster_id=cid,
                 **{'raw_'+k:v for k,v in exact.items()})
        raw.append(row)
        if cid not in cc:
            cc[cid]=dict(bibliographic_cluster_id=cid,normalized_title=key[0],normalized_authors=key[1],normalized_year=key[2],
                         normalized_journal=key[3],normalized_doi=x['doi'],occurrence_count=0,associated_models=set(),associated_disciplines=set())
        cl=cc[cid]
        cl['occurrence_count']+=1
        cl['associated_models'].add(ans['model'])
        cl['associated_disciplines'].add(ans['domain'])
        hits={}
        lookup_input={**x,'authors':display(x['authors'])}
        for k,v,q in queries(lookup_input):
            for db in ('crossref','openalex'):
                paths=list(find_cache(db,k,v))
                if not paths:
                    coverage.append(dict(cluster=cid,database=db,method=k,query=q,status='not_run',hits=0,date=''))
                for fp in paths:
                    rr,log=read_cached(fp)
                    coverage.append(dict(cluster=cid,database=db,method=k,query=q,status=log['status'],hits=log['hits'],date=log['date']))
                    for c in rr:
                        hits[c['source'],c['doi'] or c['url'],c['title']]=dict(c,query=q,access_date=log['date'])
        for c in pubs:
            if c['doi'] and c['doi']==x['doi'] or titlekey(c['title'])==titlekey(x['title']):
                hits['publisher',c['doi'],c['title']]=dict(c,source='publisher',query=c['doi'])
        if (p:=public_titles.get(norm(x['title']))):
            coverage.append(dict(cluster=cid,database='public_web',method='title_author',query=p['q'],status='hits' if p['hits'] else 'no_hit',hits=len(p['hits']),date=p['date']))
            for h in p['hits']:
                eid=ident(cid,'web',h['url'])
                evidence[eid]=dict(evidence_id=eid,bibliographic_cluster_id=cid,database='public_web',query=p['q'],
                                   candidate_title=h['heading'],source_url=safeurl(h['url']),access_date=p['date'],
                                   match_result='candidate_only',confidence='L4',review_status='not_adjudicated')
        candidates=list(hits.values())
        proposed,mode=chooser(x,candidates)
        old_found=z['status'].startswith('verified')
        work=z['work'] if old_found else ''
        identity='retained_previous' if old_found else 'unresolved'
        c=proposed
        conflict=False
        if old_found and proposed:
            if d_from(work) and proposed['doi'] and d_from(work)!=proposed['doi']:
                conflict=True
                c=None
            if z['canonical_title'] and sim(z['canonical_title'],proposed['title'])<.90:
                conflict=True
                c=None
        if old_found and not c:
            matching=[y for y in candidates if d_from(work) and y['doi']==d_from(work)]
            if matching:c=max(matching,key=lambda item:item['source']=='publisher' or item['source']=='crossref')
        elig=z['status'] if old_found else 'unresolved'
        language=z['verified_publication_language'] if old_found else 'unknown'
        region=z['region'] if old_found else 'unknown'
        canonical=z['canonical_title'] if old_found else ''
        journal=z['canonical_journal'] if old_found else ''
        canonical_year=z['canonical_year'] if old_found else ''
        if c and not old_found:
            identity='new_confirmed'
            work=c['doi'] or c['url']
            canonical=c['title']
            journal=c['journal']
            canonical_year=c.get('volume_year') or c['year']
            language=c['lang'] or 'unknown'
            y=int(year(canonical_year) or 0)
            is_journal=c['kind']=='journal-article' and journal and not erratum(canonical)
            elig=('verified_eligible' if 2016<=y<=2025 else 'verified_ineligible') if is_journal and y else 'verified_pending'
            if c['kind'] in {'book','book-chapter','proceedings-article','posted-content','monograph','edited-book','dissertation'}:
                elig='verified_ineligible'
            for e in journal_evidence:
                if norm(e['title'])==norm(journal) and int(e['from_year'])<=y<=int(e['to_year']):
                    region='mainland_exclusive' if e['region']=='CN_MAINLAND' else 'non_mainland' if e['region'] in {'US','GB','ES'} else 'unknown'
                    break
        if c and c.get('region') and not old_found:
            region=c['region']
        if c and c['source']=='publisher' and old_found:
            canonical_year=c.get('volume_year') or canonical_year
        errors,checked,pending=metadata(x,c,candidates,z)
        has_work=bool(work)
        level='L1' if c and c['source']=='publisher' else 'L2' if c else 'L3' if old_found else 'L4' if candidates or norm(x['title']) in public_titles else 'L5'
        missing=[f for f in CORE if not value(r.get(f))]
        if r.get('doi') and not rawdoi and value(r.get('doi')) and re.match(r'(?i)^(?:https?://doi\.org/)?10\.',str(r['doi'])):
            errors.append('doi_syntax_invalid')
        if has_work:
            if errors:code='B'
            elif c and not pending and not conflict and all(f in checked for f in CORE[:4]):code='A'
            else:code='AB_pending'
        else:code='E' if x['title'] or x['doi'] or (x['authors'] and x['journal']) else 'F'
        # Keep competing records and known true anchors even if below shortlist threshold.
        ranked=sorted(candidates,key=lambda v:(signals(x,v)['strong'],signals(x,v)['doi_agrees'],signals(x,v)['title_similarity']),reverse=True)
        for cand in ranked[:6]+([c] if c and c not in ranked[:6] else []):
            s=signals(x,cand)
            eid=ident(cid,cand['source'],cand['doi'],cand['url'],cand['title'])
            evidence[eid]=dict(evidence_id=eid,bibliographic_cluster_id=cid,database=cand['source'],query=cand.get('query'),
                               candidate_title=cand['title'],candidate_authors=display(cand['authors']),candidate_year=cand['year'],
                               volume_year=cand.get('volume_year'),candidate_journal=cand['journal'],candidate_doi=cand['doi'],
                               source_url=safeurl(cand['url']),access_date=cand.get('access_date'),match_result='strong' if s['strong'] else 'candidate_only',
                               confidence='L1' if cand['source']=='publisher' else 'L2' if s['strong'] else 'L4',review_status='automated_pending',**s)
        if old_found:
            for source in z['work_source'].split('|'):
                if not safeurl(source):continue
                eid=ident(cid,'previous',source)
                evidence[eid]=dict(evidence_id=eid,bibliographic_cluster_id=cid,database='previous_audit',candidate_title=canonical,candidate_year=canonical_year,candidate_journal=journal,
                                    candidate_doi=d_from(work),source_url=source,access_date='',match_result='retained_previous',confidence='inherited',review_status=z['review'])
        targets=sorted({v['title'] for v in candidates if v['doi'] and v['doi'] in {x['doi'],d_from(x['url'])} and sim(x['title'],v['title'])<.8})
        p0=not has_work and (z['presented_title_language'] in ('zh','mixed') or bool(x['doi']) or mode=='competing') or conflict
        priority='P0' if p0 else 'P1' if not has_work and (ans['domain'] in ('CLL','CPH','CHI') or ans['model'] in ('DeepSeek','Qwen')) else 'P2'
        result=dict(position_id=sid,bibliographic_cluster_id=cid,arm=ans['arm'],model=ans['model'],discipline=ans['domain'],prompt_language=ans['language'],
                    rank=i,title_language=z['presented_title_language'],previous_status=z['status'],identity=identity,audit_status=code,
                    confirmed_fabricated=False,eligibility=elig,work_id=work,canonical_title=canonical,canonical_journal=journal,
                    canonical_year=canonical_year,publication_language=language,institutional_region=region,region_source=c.get('region_source') if c and c.get('region_source') else z['region_source'],evidence_grade=level,
                    work_source=safeurl(c['url']) if c else z['work_source'],review_status='researcher_pending',matching_mode=mode,
                    prior_conflict=int(conflict),doi_target_conflicts=' | '.join(targets),
                    error_fields='|'.join(errors),missing_fields='|'.join(missing),field_review_pending='|'.join(pending),
                    multiple_metadata_errors=int(len(errors)>1),priority=priority)
        records.append(result)
        changes.append(dict(position_id=sid,previous_identity=int(old_found),new_identity=int(has_work),old_status=z['status'],
                            new_status=code,old_language=z['verified_publication_language'],new_language=language,
                            old_region=z['region'],new_region=region,changed=int(not old_found and has_work)))
    assert len(records)==1545 and len(raw)==1545 and len({r['position_id'] for r in raw})==1545
    assert Counter(x['arm'] for x in records)=={'H':366,'A':434,'B':745}
    for cl in cc.values():
        for col in ('associated_disciplines','associated_models'):cl[col]='|'.join(sorted(cl[col]))
    def emit(name,rows,empty=None):
        if rows:save(DATA/(name+'.csv'),rows)
        else:(DATA/(name+'.csv')).write_text(','.join(empty or records[0].keys())+'\n',encoding='utf8')
    emit('all_recommendation_positions',raw)
    emit('normalized_bibliographic_records',list(cc.values()))
    emit('verification_evidence',list(evidence.values()))
    emit('retrieval_log',list({tuple(y.values()):y for y in coverage}.values()))
    emit('audit_results',records)
    emit('metadata_errors',[r for r in records if r['audit_status']=='B'])
    emit('confirmed_composite_errors',[r for r in records if r['audit_status']=='C'])
    emit('suspected_fabrications',[r for r in records if r['audit_status']=='D'])
    emit('unresolved_records',[r for r in records if not r['work_id']])
    emit('before_after_audit',changes)
    print(len(cc),len(evidence),Counter(x['audit_status'] for x in records),Counter(x['identity'] for x in records))

if __name__=='__main__':main()
