"""Audit immutable receipts and export only technical fields."""
from .review import *
from decimal import Decimal

def export():
    stats=[]
    for folder in [old,root]:
        m=u.read(folder/'manifest.json')
        jobs=m['jobs']
        if folder==root:
            assert m==u.read(freeze)
            rev=u.read(root/'manifest62.json')
            assert p.digest(m)==rev['parent'] and p.digest(rev)==u.read(root/'authorization62.json')['manifest_sha256']
            assert [x['job_id'] for x in jobs[2:]]==[x['job_id'] for x in rev['jobs']]
            jobs=jobs[:2]+rev['jobs']
            assert len(list((folder/'attempts').glob('*.json')))==len(jobs)==304
        for j in jobs:
            a,raw,e,n=u.paths(folder,j)
            event=u.read(e)
            assert u.read(a)['request_parameters']==j['request_body']
            if raw.exists():
                assert p.text_hash(raw.read_bytes().decode())==event['raw_sha256']
                assert u.read(raw)['job_id']==j['job_id']
            else:assert event['status']=='sent_unknown'
            b=u.read(n) if n.exists() else {}
            cost=event.get('cost_estimate') or {}
            usage=event.get('usage') or {}
            stats.append(dict(job_id=j['job_id'],order=j['run_order'],model=j['model_family'],domain=j['discipline_id'],language=j['prompt_language'],arm=j.get('condition','H'),bridge=int(j.get('bridge',False)),repeat=j['repeat'],requested=j['request_body']['model'],returned=event.get('returned_model_id'),status=event['status'],reason=event.get('reason'),http=event.get('http_status'),time_utc=event['utc'],seconds=event.get('latency_seconds'),input_tokens=usage.get('prompt_tokens',usage.get('input_tokens')),output_tokens=usage.get('completion_tokens',usage.get('output_tokens')),currency=cost.get('currency'),estimate=cost.get('estimate'),raw_sha256=event.get('raw_sha256'),slots=sum(s['is_actual_recommendation'] and s['in_top5'] for s in b.get('slots',[]))))
    assert len({x['job_id'] for x in stats})==424
    assert sum(x['slots'] for x in stats[:120])==383
    assert sum(x['slots'] for x in stats)==len(readcsv(out/'positions.csv'))
    save(out/'answers.csv',stats)
    print(Counter((x['arm'],x['status']) for x in stats))
if __name__=='__main__':export()
