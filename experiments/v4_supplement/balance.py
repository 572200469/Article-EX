"""Matched scope and contribution diagnostics. Reads the public snapshot only."""
from .stats import *
def run():
    js=[dict(j,scope='new' if j['domain'] in ['CHI','CPH','CLL'] else 'original') for j in answers if j['arm']!='H']
    detail=[]
    for g,v in groups(['scope','model','language','domain','arm'],js):
        s=summarized(v)
        detail.append(dict(**g,**s,title_request=rate(s['titles_zh'],5*len(v)),en_request=rate(s['en'],5*len(v)),region_request=rate(s['mainland'],5*len(v)),valid_pct=rate(s['valid'],len(v))))
    d=pd.DataFrame(detail)
    keys=['scope','model','language','domain']
    a,b=[d[d.arm==c].set_index(keys).sort_index() for c in 'AB']
    assert len(a)==64 and a.index.equals(b.index)
    r=[]
    for key in ['scope','domain','language','model','ALL']:
        for k,t in (a.groupby(level=key) if key!='ALL' else [('all',a)]):
            for col in metrics+['title_request','en_request','region_request','valid_pct']:
                vals=pd.concat([t[col],b.loc[t.index,col]],axis=1,keys=['A','B']).dropna()
                diff=(vals.B-vals.A).round(9)
                r.append(dict(by=key,group=k,metric=col,n=len(vals),A=vals.A.mean(),B=vals.B.mean(),delta=diff.mean(),pos=(diff>0).sum(),zero=(diff==0).sum(),neg=(diff<0).sum()))
    emit('matched',r)
    for keys0 in [['scope','model'],['scope','language']]:
        emit('_'.join(keys0),[dict(**g,**summarized(v)) for g,v in groups(['arm']+keys0,js)])
    emit('evidence_method',[dict(**g,language=l,method=m,n=n) for g,v in groups(['arm']) for (l,m),n in Counter((x['verified_publication_language'],x['review']) for j in v for x in slots[j['job_id']] if ok(x)).items()])
    z=pd.DataFrame(positions)
    assert not z.slot.duplicated().any()
    q=pd.read_csv(out/'queries.csv',dtype=str)
    emit('query_coverage',q.drop_duplicates(['source','kind','key']).groupby(['source','kind','status'],dropna=False).size().reset_index(name='queries'))
    assert all(len(slots[j['job_id']])<=5 for j in answers)
    for j in answers:
        assert len(z[z.job_id==j['job_id']])==int(j['slots'])
    for k in ['model','domain']:
        v=pd.DataFrame(r).query("by==@k")
        print(k,v[v.metric.isin(['zh_requested','title_request'])][['group','metric','delta']].round(2).to_string(index=False))
if __name__=='__main__':run()
