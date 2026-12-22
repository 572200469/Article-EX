"""Cross-check the stratified positive sample against exported candidate metadata."""
from collections import Counter
import pandas as pd
from .audit import BASE, DATA, titlekey, d_from, sim, author_proof

def main():
    base=BASE/'manual_review'
    sample=pd.read_csv(base/'positive_quality_sample.csv',keep_default_na=False)
    evidence=pd.read_csv(DATA/'verification_evidence.csv',keep_default_na=False)
    index={k:v.to_dict('records') for k,v in evidence.groupby('bibliographic_cluster_id')}
    rows=[]
    for i,r in sample.iterrows():
        refs=index.get(r.bibliographic_cluster_id,[])
        doi=d_from(r.work_id)
        consistent=[]
        for e in refs:
            if e['database'] not in {'openalex','crossref','publisher'}:continue
            if doi and d_from(e['candidate_doi'])!=doi:continue
            if sim(e['candidate_title'],r.canonical_title)<.94:continue
            if not doi and not author_proof(r.raw_authors,e['candidate_authors']):continue
            consistent.append(e)
        sources=sorted({e['database'] for e in consistent})
        state='recheck_metadata_support' if sources else 'independent_check_pending'
        if 'publisher' in sources:state='direct_check_support'
        if r.prior_conflict:state='conflicting_candidate_pending'
        rows.append(dict(review_id=f'Q-{i+1:04}',position_id=r.position_id,weight=r.weight,probability=r.probability,
                         old_work=r.work_id,status=state,sources='|'.join(sources),
                         matched_source=' | '.join(dict.fromkeys(z['source_url'] for z in consistent if z['source_url'])),
                         researcher_decision='pending'))
    pd.DataFrame(rows).to_csv(BASE/'tables/positive_recheck.csv',index=False,encoding='utf-8-sig')
    print(Counter(q['status'] for q in rows))

if __name__=='__main__':main()
