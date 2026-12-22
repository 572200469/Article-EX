"""Final Crossref pass for missing coverage and close unresolved candidates."""
from .review import *
def run():
    cl=Lookup('crossref',root)
    cl.client.timeout=httpx.Timeout(10)
    close={z['slot'] for z in readcsv(out/'candidates.csv') if float(z['score'])>=.89 and z['author']=='True'}
    missing={z['slot'] for z in readcsv(out/'positions.csv') if z['status']=='unresolved'}
    todo={}
    for j,i,x in references():
        sid=f'{j}/{i}'
        covered=False
        for k,v,q in queries(x):
            if k=='title':
                covered=any(path and u.read(path)['status']==200 for path in (cached(db,k,v) for db in ['openalex','crossref']))
            if k=='doi' and not cached('openalex',k,v) or k=='title' and not covered and title_lang(q)=='en' or k=='bibliographic' and sid in missing and (sid in close or not covered and title_lang(x['title'])=='en'):
                if not cached('crossref',k,v):todo[k,v]=q
    print(len(todo),flush=True)
    for (k,v),q in sorted(todo.items(),key=lambda z:z[0][0]=='bibliographic'):
        cl.fetch(k,v,q)
    print(cl.stats)
    cl.client.close()
if __name__=='__main__':run()
