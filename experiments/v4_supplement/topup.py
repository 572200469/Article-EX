"""Recheck daily free credit after first lookup pass, only previously unqueried titles."""
from .lookup import *
def run():
    db='openalex'
    cl=Lookup(db,root)
    assert cl.credits>=0
    while cl.credits>=10 and not cl.disabled:
        todo={}
        for j,i,x in references():
            for k,v,q in queries(x):
                if k=='title' and not cached(db,k,v) and not cached('crossref',k,v) and not re.search('[一-龥]',q):
                    todo[v]=q
        if not todo:
            if len(list((root/'events').glob('*.json')))==304:break
            time.sleep(15)
        for v,q in todo.items():
            if cl.credits<10 or cl.disabled:break
            cl.fetch('title',v,q)
        print(cl.stats,cl.credits,flush=True)
if __name__=='__main__':run()
