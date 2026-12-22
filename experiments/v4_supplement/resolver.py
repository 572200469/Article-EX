"""Public DOI resolver only. Never follow arbitrary destinations."""
from .lookup import *
from urllib.parse import urlsplit
def main():
    folder=root/'resolver'
    folder.mkdir(exist_ok=True)
    with httpx.Client(timeout=6,follow_redirects=False) as client:
        while True:
            ds={doi(x.get('doi')) or doi(x.get('url')) for j,i,x in references()}-{''}
            todo=[]
            for d in sorted(ds):
                if not re.fullmatch(r'10\.\d{4,9}/[a-zA-Z0-9._:()\-;/]+',d):continue
                fp=folder/(hashlib.sha256(d.encode()).hexdigest()+'.json')
                if fp.exists():continue
                evidence=[cached(db,'doi',d) for db in ['crossref','openalex']]
                if any(z and u.read(z).get('status')==200 for z in evidence):continue
                todo.append((d,fp))
            if not todo:
                if len(list((root/'events').glob('*.json')))==304:break
                time.sleep(10)
            for d,fp in todo:
                try:
                    res=client.head('https://doi.org/'+quote(d,safe='/'))
                    if res.status_code in [429,403]:return
                    record={'http':res.status_code,'target_host':urlsplit(res.headers.get('location','')).hostname}
                except httpx.HTTPError as e:record={'http':type(e).__name__}
                u.write_new(fp,dict(doi=d,time=u.now(),**record))
                time.sleep(.45)
    print(len(list(folder.glob('*.json'))))
if __name__=='__main__':main()
