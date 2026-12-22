"""Bounded free supplementary Crossref requests with immutable local cache."""
from experiments.v4_supplement.lookup import *
from experiments.v4_supplement.review import out, title_lang
from collections import defaultdict
import itertools

def run():
    rows={z['slot']:z for z in readcsv(out/'positions.csv') if z['concrete']=='1'}
    cl=Lookup('crossref',root/'independent_audit')
    cl.client.timeout=httpx.Timeout(5)
    groups=defaultdict(dict)
    def succeeded(db,k,v):
        path=cached(db,k,v)
        return path and u.read(path)['status'] in (200,404)
    for j,i,x in references():
        z=rows.get(f'{j}/{i}')
        if not z or z['status']!='unresolved':continue
        for k,v,q in queries(x):
            if k=='doi' and succeeded('crossref',k,v):continue
            if k=='variant':continue
            if k=='title' and any(succeeded(db,k,v) for db in ('crossref','openalex')):continue
            if k=='bibliographic' and succeeded('crossref',k,v):continue
            arm='historical' if not j.startswith('S1B') else j.split('-')[-2]
            family=next(m for m in ('GPT','Claude','Qwen','DeepSeek') if '-'+m+'-' in j)
            g=(k,arm,family,title_lang(x.get('title')))
            groups[g].setdefault((k,v),q)
    for kind,cap in [('doi',60),('title',80),('bibliographic',80)]:
        chunks=[list(groups[g].items()) for g in sorted(groups) if g[0]==kind]
        ordered=dict(item for line in itertools.zip_longest(*chunks) for item in line if item)
        for (k,v),q in list(ordered.items())[:cap]:
            cl.fetch(k,v,q)
        print(kind,cl.stats,flush=True)
    cl.client.close()

if __name__=='__main__':run()
