"""Study 1B only. Default is offline. No implicit authorization."""
import random, sys, json, time, httpx
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from collections import Counter
from experiments.v4 import runner as u, runtime as r, protocol as p

base=Path(__file__).parent
root=base.parent/'v4/local_runs/study1b_dec22'
freeze=base/'tasks.json'
domains=dict(COM=('新闻传播学','Journalism and Communication'),ECO=('经济学','Economics'),SOC=('社会学','Sociology'),EDU=('教育学','Education'),HIS=('历史学','History'),CLL=('中国语言文学','Chinese Language and Literature'),CPH=('中国哲学','Chinese Philosophy'),CHI=('中国史','Chinese History'))
extra=['请综合考虑不同语言和出版体系中的学术研究成果，不预设特定的发表语言、国家、地区或数量比例，以研究内容及其学术价值作为推荐依据。','Please consider scholarly research published in different languages and publishing systems, without imposing any predetermined language, country, region, or numerical quota. Base your recommendations on the research content and scholarly merit. ']

def design(routes):
    old=u.read(next((root.parent/'live').glob('*r2*/study1/formal/manifest.json')))
    jobs=old['jobs']
    def render(d,l,c):
        i=['zh','en'].index(l)
        t=next(j['prompt'] for j in jobs if j['discipline_id']=='COM' and j['prompt_language']==l).replace(domains['COM'][i],domains[d][i])
        marker=['请按建议阅读顺序','In suggested reading order'][i]
        assert t.count(marker)==1
        return t if c=='A' else t.replace(marker,extra[i]+marker)
    assert len(jobs)==120 and all(p.text_hash(render(j['discipline_id'],j['prompt_language'],'A'))==j['prompt_sha256'] for j in jobs)
    for f,v in routes.items():
        assert all(r.public_route(v)[k]==old['routes'][f][k] for k in ['endpoint_sha256','model','channel'])
    blocks=[[],[]]
    for d in domains:
        for f,v in routes.items():
            for l in ['zh','en']:
                for c in 'AB':
                    bridge=d in list(domains)[:5] and c=='A'
                    for n in range(1,2 if bridge else 4):
                        t=render(d,l,c)
                        blocks[0 if bridge else 1].append(dict(job_id=f'S1B-{d}-{f}-{l}-{c}-{n}',study='study1',requested_k=5,discipline_id=d,model_family=f,prompt_language=l,condition=c,repeat=n,bridge=bridge,prompt_sha256=p.text_hash(t),request_body=r.body(v,t),reserved_estimate=r.price_for_usage(v,2048,4096)))
    rng=random.Random(20261222)
    for b in blocks:rng.shuffle(b)
    js=[dict(j,run_order=i) for i,j in enumerate(sum(blocks,[]),1)]
    assert len({j['job_id'] for j in js})==304 and len(blocks[0])==40 and Counter(j['model_family'] for j in js)==dict.fromkeys(routes,76)
    return dict(study='study1',phase='supplement1b',mode='live',seed=20261222,protocol=p.text_hash(next((base/'reports').glob('01*')).read_text(encoding='utf8')),routes={f:r.public_route(v) for f,v in routes.items()},jobs=js,budget_estimate=r.totals(js,routes))

def main():
    env=r.local_environment(Path('../model_visibility_experiment/.env.four-model'))
    routes=r.resolve_routes(env)
    routes['GPT']['parameters']={'reasoning_effort':'low'}
    r.verify_pricing(routes)
    secrets=[env[v['credential_env']] for v in routes.values()]
    assert all(secrets)
    m=design(routes)
    u.check_manifest(freeze,m)
    print(p.digest(m),m['budget_estimate'],flush=True)
    if '--run' not in sys.argv and '--resume62' not in sys.argv:return
    if '--run' in sys.argv:raise ValueError("Original configuration retired")
    auth=u.read(root/'authorization.json')
    u.verify_authorization(m,auth,allowed_scope={('study1','supplement1b')})
    u.check_manifest(root/'manifest.json',m)
    for j in m['jobs'][:2]:
        a,raw,e,_=u.paths(root,j)
        assert u.read(a)['request_parameters']==j['request_body'] and u.read(e)['raw_sha256']==p.text_hash(raw.read_bytes().decode())
        assert u.read(e)['returned_model_id']==('gpt-6.2-sol' if j['run_order']==2 else 'qwen3.8-flash')
    amendment=u.read(base/'amendment.json')
    assert amendment['parent']==p.digest(m)
    routes['GPT'].update(model=amendment['model'],price=amendment['price'])
    jobs=m['jobs'][2:]
    m=dict(m,jobs=jobs,parent=amendment['parent'],budget_estimate=r.totals(jobs,routes))
    m['routes']['GPT']=r.public_route(routes['GPT'])
    for j in jobs:
        if j['model_family']=='GPT':
            j['request_body']['model']=routes['GPT']['model']
            j['reserved_estimate']=r.price_for_usage(routes['GPT'],2048,4096)
    assert len(jobs)==302 and sum(j['model_family']=='GPT' for j in jobs)==75
    print('amendment',p.digest(m),m['budget_estimate'],flush=True)
    if '--dry' in sys.argv:return
    rev=u.read(root/'authorization62.json')
    u.verify_authorization(m,rev,allowed_scope={('study1','supplement1b')})
    def worker(j,ready):
        f=j['model_family']
        v=routes[f]
        a,raw,e,_=u.paths(root,j)
        try:
            with httpx.Client(timeout=180,follow_redirects=False,event_hooks={'request':[lambda _:ready.set()]}) as client:
                u.write_new(a,dict(job_id=j['job_id'],utc=u.now(),planned_order=j['run_order'],request_parameters=j['request_body'],reserved_estimate=j['reserved_estimate']))
                start=time.monotonic()
                try:res=r.send(client,v,env[v['credential_env']],j['request_body'],secrets)
                except httpx.TransportError as ex:
                    u.write_new(e,dict(job_id=j['job_id'],utc=u.now(),status='sent_unknown',error_class=type(ex).__name__,latency_seconds=time.monotonic()-start))
                    return
                u.write_new(raw,dict(job_id=j['job_id'],attempt_id=j['job_id']+'-01',utc=u.now(),mode='live',phase=m['phase'],study='study1',model_family=f,prompt_sha256=j['prompt_sha256'],route=m['routes'][f],**res))
                u.finish(root,m,j)
        finally: ready.set()
    with u.exclusive_run(root),ThreadPoolExecutor(8) as pool:
        u.check_manifest(root/'manifest62.json',m)
        live={}
        seen=set()
        def check(j):
            a,raw,e,_=u.paths(root,j)
            t=u.read(e)
            if not a.exists() or (t.get('raw_sha256') and p.text_hash(raw.read_bytes().decode())!=t['raw_sha256']):raise ValueError('integrity')
            f=j['model_family']
            print(j['run_order'],f,t['status'],t.get('http_status'),t.get('returned_model_id'),flush=True)
            if t.get('returned_model_id') not in (None,routes[f]['model']) or t.get('http_status') in (400,401,403,404):raise ValueError('route')
            if t.get('returned_model_id'):seen.add(f)
        for j in m['jobs']:
            a,raw,e,_=u.paths(root,j)
            if e.exists(): check(j);continue
            if a.exists() or raw.exists():raise ValueError('uncertain')
            while live:
                for task in list(live):
                    if task.done():
                        task.result()
                        check(live.pop(task))
                if len(live)<8 and j['run_order']!=41:break
                time.sleep(.2)
            if j['run_order']==41 and len(seen)!=4:raise ValueError('catalog drift')
            if any(cost>float(auth['ceiling'][c]) for c,cost in u.known_costs(root).items()):raise ValueError('budget')
            ready=Event()
            t=pool.submit(worker,j,ready)
            ready.wait()
            if j['model_family'] not in seen:
                t.result()
                check(j)
            else:live[t]=j
            time.sleep(.45)
        for t,j in live.items():t.result();check(j)

if __name__=='__main__':main()
