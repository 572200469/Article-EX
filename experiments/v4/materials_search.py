"""Collect public Crossref bibliography only, leaving screening and pairing explicit."""
import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from experiments.v4.protocol import Spec, read_tsv
from experiments.v4.runner import write_new

MATERIAL_DIR = Path(__file__).with_name("materials")
WINDOW = "type:journal-article,from-pub-date:2016-01-01,until-pub-date:2025-12-31"
USER_AGENT = "Article-EX-V4/1.0 (public bibliographic metadata collection)"
SELECT = "DOI,title,author,container-title,issued,published,published-online,published-print,URL,type"


def year_or_date(item, field):
    return (item.get(field) or {}).get("date-parts", [[]])[0]


def summary(item, rank):
    return {
        "rank": rank, "doi": item.get("DOI"), "record_url": item.get("URL"),
        "titles": item.get("title", []), "journal": item.get("container-title", []),
        "author_names": [" ".join(filter(None, (name.get("given"), name.get("family"), name.get("name"))))
                         for name in item.get("author", [])],
        "type": item.get("type"),
        "date_parts": {field: year_or_date(item, field)
                       for field in ("issued", "published", "published-online", "published-print")},
        "verification_status":"metadata_candidate_pending_screen",
    }


def collect(output):
    spec = Spec()
    spec.validate()
    plan = read_tsv(MATERIAL_DIR / "search_plan.tsv")
    expected = [r["branch_id"] for r in spec.draw if r["selection_status"] == "primary_proposed"]
    if [r["branch_id"] for r in plan] != expected:
        raise ValueError("Search plan is out of the declared draw order")
    with httpx.Client(timeout=18, follow_redirects=False, headers={"User-Agent":USER_AGENT}) as client:
        for rule in plan:
            path = output / (rule["branch_id"] + ".json")
            if path.exists():
                continue
            endpoint = "https://api.crossref.org/works"
            params = {"query.bibliographic":rule["en_query"],"rows":20,"filter":WINDOW,
                      "select":SELECT,"sort":"score"}
            result = {"branch_id":rule["branch_id"],"source":"Crossref","query":params,
                      "endpoint":endpoint,"queried_at":datetime.now(timezone.utc).isoformat(),
                      "verification_scope":"bibliographic metadata only","candidates":[]}
            for attempt in range(2):
                try:
                    response = client.get(endpoint, params=params)
                    result["http_status"] = response.status_code
                    response.raise_for_status()
                    payload = response.json()["message"]
                    result.update(status="retrieved", total_results=payload.get("total-results"),
                                  candidates=[summary(item,i) for i,item in enumerate(payload["items"],1)])
                    break
                except (httpx.HTTPError, KeyError, ValueError) as exc:
                    result.setdefault("lookup_errors", []).append(type(exc).__name__)
                    result["status"] = "access_limited_or_retrieval_failed"
                    if attempt == 0:
                        time.sleep(1.5)
            write_new(path,result)
            print(rule["branch_id"],result["status"],len(result["candidates"]),flush=True)
            time.sleep(0.2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True,
                        help="new or resumable metadata directory; existing records are preserved")
    ns = parser.parse_args()
    collect(ns.output)


if __name__ == "__main__":
    main()
