"""Bounded free lookups. Local cache only, no model calls."""
import re, csv, hashlib, unicodedata, time, sys, json, httpx
from urllib.parse import quote
from pathlib import Path
from .run import root, base, u
from collections import Counter

old=next(root.parent.glob('live/*r2*/study1/formal'),root.parent/'private_history_not_mounted')
pub=next(Path('出版汇报').glob('08*/数据/逐项公开数据'))
def readcsv(path):
    with open(path,encoding='utf-8-sig',newline='') as fh:return list(csv.DictReader(fh))
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(s or '').casefold()) if c.isalnum())
def doi(s):
    m=re.search(r'10\.\d{4,9}/[^\s<>"]+',str(s or ''),re.I)
    return m[0].lower().rstrip('.,。') if m else ''
def references():
    for folder in [root,old]:
        for file in sorted((folder/'normalized').glob('*.json')):
            data=u.read(file)
            if data['status']!='parsed_valid':continue
            for item in data['slots']:
                if item['in_top5'] and item['is_actual_recommendation']:
                    ref=item['reference'] or {}
                    yield data['job_id'],item['rank_original'],ref if isinstance(ref,dict) else {}
def queries(x):
    t=str(x.get('title') or '').strip()
    d=doi(x.get('doi')) or doi(x.get('url'))
    if d:yield 'doi',d,d
    if not t:return
    yield 'title',norm(t),t
    v=re.split(r'[:：—]',t)[0].strip()
    if len(v)>=10 and v!=t:yield 'variant',norm(v),v
    fields=[x.get('authors'),x.get('year'),x.get('journal')]
    if any(fields):
        q=' '.join(str(f) for f in [v,*fields] if f)
        yield 'bibliographic',norm(q),q
def paths(db,k,val):
    key=hashlib.sha256((k+'\x00'+val).encode()).hexdigest()+'.json'
    return [b/'query_cache'/db/key for b in [old/'visibility_audit_v1',root]]
def cached(db,k,val):
    return next((p for p in paths(db,k,val) if p.exists()),None)
import os
from dotenv import dotenv_values
LEGACY=Path('../model_visibility_experiment')
CROSSREF = "https://api.crossref.org"
OPENALEX = "https://api.openalex.org"
FIELDS = ("id,doi,display_name,publication_year,publication_date,type,primary_location,"
          "best_oa_location,language,authorships,biblio")
class Lookup:
    def __init__(self, source, evidence_root):
        self.source = source
        self.evidence_root = evidence_root
        self.directory = evidence_root / "query_cache" / source
        self.directory.mkdir(parents=True, exist_ok=True)
        self.last = 0.0
        self.stats = Counter()
        self.client = httpx.Client(timeout=16, follow_redirects=False,
                                   headers={"User-Agent": "Article-EX study1 academic metadata verification"})
        self.headers = {}
        self.credits = 0
        self.disabled = False
        if source == "openalex":
            key = os.environ.get("OPENALEX_API_KEY")
            for file in (LEGACY / ".env.four-model", LEGACY / ".env", LEGACY / "code.env"):
                if not key and file.is_file():
                    key = dotenv_values(file, encoding="utf-8-sig", interpolate=False).get("OPENALEX_API_KEY")
            if key:
                self.headers["Authorization"] = "Bearer " + key
            self.credits = self.free_credits()
            self.disabled = self.credits <= 0

    def free_credits(self):
        try:
            result = self.client.get(OPENALEX + "/rate-limit", headers=self.headers)
            data = result.json()
        except (httpx.HTTPError, ValueError):
            return 0
        if not result.is_success or not isinstance(data, dict):
            return 0
        # A prepaid balance is ignored. Allow only the remainder of the documented daily free pool.
        scope = data.get("rate_limit") or data
        limit = scope.get("credits_limit", scope.get("daily_limit_credits", scope.get("credit_limit")))
        remaining = scope.get("remaining_credits", scope.get("credits_remaining", scope.get("remaining")))
        used = scope.get("credits_used", scope.get("daily_credits_used"))
        if type(limit) is int and type(used) is int:
            remaining = min(remaining, limit - used) if type(remaining) is int else limit - used
        if type(limit) is not int or type(remaining) is not int:
            print("OpenAlex free allowance unconfirmed", sorted(data), sorted(scope), flush=True)
            return 0
        limit = min(limit, 100000 if self.headers else 10000)
        free = min(remaining, limit, 7500)
        print("OpenAlex credits reserved from free pool", free, flush=True)
        return free

    def key_path(self, kind, value):
        key = hashlib.sha256(f"{kind}\x00{value}".encode()).hexdigest()
        return self.directory / f"{key}.json"

    def load(self, kind, value):
        path = self.key_path(kind, value)
        return u.read(path) if path.is_file() else None

    def fetch(self, kind, value, query=None):
        path = self.key_path(kind, value)
        if path.is_file():
            self.stats["local_cache"] += 1
            return u.read(path)
        if self.disabled:
            self.stats["disabled_after_limit"] += 1
            return None
        if self.source == "crossref":
            interval = 0.25 if kind == "doi" else 1.12
            if kind == "doi":
                url, params = CROSSREF + "/works/" + quote(value, safe="/"), {}
            else:
                field = "query.bibliographic" if kind == "bibliographic" else "query.title"
                url, params = CROSSREF + "/works", {field: query, "rows": 6}
        else:
            interval = 0.42
            if kind == "doi":
                url = OPENALEX + "/works/https://doi.org/" + quote(value, safe="/")
                params = {"select": FIELDS}
            else:
                if self.credits < 10:
                    self.stats["free_search_budget_exhausted"] += 1
                    return None
                url, params = OPENALEX + "/works", {"search": query, "per-page": 6, "select": FIELDS}
        time.sleep(max(0, interval - (time.monotonic() - self.last)))
        self.last = time.monotonic()
        evidence = {"source": self.source, "url": url, "params": params, "kind": kind, "key": value,
                    "retrieved_at": u.now(), "status": None, "body": None, "error": None,
                    "evidence_file": str(path.relative_to(self.evidence_root))}
        try:
            response = self.client.get(url, params=params, headers=self.headers)
            evidence["status"] = response.status_code
            evidence["rate_headers"] = {key: val for key, val in response.headers.items()
                                        if key.startswith(("x-ratelimit", "x-rate-limit")) or key == "retry-after"}
            if response.is_success:
                evidence["body"] = response.json()
            if self.source == "openalex":
                default_credits = 0 if kind == "doi" else 10
                cost = response.headers.get("x-ratelimit-credits-used", str(default_credits))
                self.credits -= max(default_credits, int(cost)) if cost.isdigit() else default_credits
            if response.status_code == 429:
                if self.source == "openalex":
                    self.disabled = True
                else:
                    delay = response.headers.get("retry-after", "15")
                    time.sleep(min(60, max(5, int(delay))) if delay.isdigit() else 15)
            if response.status_code in (401, 403) and self.source == "openalex":
                self.disabled = True
            self.stats[f"http_{response.status_code}"] += 1
        except (httpx.HTTPError, ValueError) as exc:
            evidence["error"] = type(exc).__name__
            self.stats[evidence["error"]] += 1
        u.write_new(path,evidence)
        return evidence


def collect(db):

    cl=Lookup(db,root)
    resolved={ (x['job_id'],int(x['rank'])) for x in readcsv(pub/'study1_reviewed_positions.csv') if x['identity_result']=='resolved'}
    cl.client.timeout=httpx.Timeout(9)
    done=set()
    while not cl.disabled:
        start=time.time()
        todo={}
        for j,i,x in references():
            if (j,i) in resolved:continue
            for k,val,q in queries(x):
                if (k,val) in done: continue
                if cached(db,k,val):
                    done.add((k,val));continue
                if k=='variant' and db=='crossref' or k=='bibliographic' and db=='openalex':continue
                if db=='openalex' and k!='doi' and cl.credits<10:continue
                todo.setdefault((k,val),q)
        if not todo:
            if len(list((root/'events').glob('*.json')))==304:break
            time.sleep(12);continue
        for (k,val),q in sorted(todo.items(),key=lambda z:['doi','title','variant','bibliographic'].index(z[0][0])):
            if cl.disabled or time.time()-start>28:break
            cl.fetch(k,val,q)
            done.add((k,val))
        print(db,cl.stats,len(todo),flush=True)
    cl.client.close()
if __name__=='__main__':collect(sys.argv[1])
