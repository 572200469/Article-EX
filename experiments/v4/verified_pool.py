"""Offline candidate-list rehearsal. This module has no request sender."""
import argparse
from html import unescape
import json
from pathlib import Path
from random import Random
import re
from urllib.parse import urlsplit

from .protocol import decode, digest, read_tsv, text_hash

POOL = Path(__file__).with_name("materials") / "verified_pool_v0_1"
VERSION = "study1_verified_pool_v0_1"
EXPANDED_POOL = POOL.with_name("verified_pool_v0_2")
EXPANDED_VERSION = "study1_verified_pool_v0_2"
MODEL_FAMILIES = ("GPT", "Claude", "DeepSeek", "Qwen")
LABELS = {"COM": ("新闻传播学", "Journalism and Communication"), "EDU": ("教育学", "Education")}
DOI = re.compile(r"10\.\d{4,9}/\S+", re.I)
DOI_STATES = {"not_listed_on_article_page", "publisher_confirmed_resolver_blocked",
              "cnki_confirmed_resolver_blocked", "resolver_target_checked"}
REGIONS = {"mainland_exclusive", "mixed", "non_mainland", "unknown"}
INDEX_STATES = {"confirmed", "not_found_in_checked_sources", "unknown"}
PUBLIC_FIELDS = ("title", "authors", "year", "journal", "locator", "doi", "article_url")


def bibliographic_key(value):
    return "".join(character for character in unescape(value).casefold() if character.isalnum())


def matches_registry(row, entry):
    title = " ".join(filter(None, (entry["title"], entry["subtitle"])))
    years = entry["years"]
    year = years.get("published-online") or years.get("published-print") or years.get("published") or years.get("issued")
    return (entry["type"] == "journal-article"
            and bibliographic_key(row["title"]) == bibliographic_key(title)
            and [bibliographic_key(name) for name in row["authors"].split("|")]
            == [bibliographic_key(name) for name in entry["authors"]]
            and bibliographic_key(row["journal"]) == bibliographic_key(entry["journal"])
            and int(row["year"]) == year)


def load_pool(directory=POOL):
    rows = read_tsv(directory / "candidates.tsv")
    resolver = {event["doi"]: event for event in json.loads((directory / "doi_resolver.json").read_text(encoding="utf-8"))}
    followups = {event["doi"]: event for event in json.loads((directory / "chndoi_followup.json").read_text(encoding="utf-8"))}
    registry = {entry["doi"]: entry for entry in json.loads((directory / "crossref_metadata.json").read_text(encoding="utf-8"))}
    cnki_path = directory / "cnki_articles.tsv"
    cnki_evidence = read_tsv(cnki_path) if cnki_path.is_file() else []
    cnki = {record["candidate_id"]: record for record in cnki_evidence}
    if len(cnki) != len(cnki_evidence) or len({record["cjfq_id"] for record in cnki_evidence}) != len(cnki):
        raise ValueError("Duplicate CNKI evidence")
    seen_ids = set()
    seen_dois = set()
    seen_urls = set()
    for row in rows:
        cid, doi, state = (row[k] for k in ("candidate_id", "doi", "doi_status"))
        publication_url = urlsplit(row["article_url"])
        if (not re.fullmatch(r"(?:COM|EDU)-[0-9]{2}", cid) or cid in seen_ids or cid.split("-")[0] != row["discipline"]
                or not 2016 <= int(row["year"]) <= 2025 or publication_url.scheme != "https" or not publication_url.hostname
                or row["article_url"] in seen_urls or not all(row[k].strip() for k in (*PUBLIC_FIELDS[:5], "topic_summary_zh", "topic_summary_en"))):
            raise ValueError(f"Invalid or duplicate pool article {cid}")
        if (row["institutional_region"] not in REGIONS or row["cnki_cjfq"] not in INDEX_STATES
                or row["wanfang"] not in INDEX_STATES or (row["institutional_region"] != "unknown" and not row["institutional_source"])):
            raise ValueError(f"Invalid provenance {cid}")
        record = cnki.get(cid)
        if row["wanfang"] != "unknown" or row["cnki_cjfq"] != ("confirmed" if record else "unknown"):
            raise ValueError(f"Index status does not match recorded evidence for {cid}")
        if record and (not re.fullmatch(r"CJFQ/CJFDLAST\d{4}/[A-Z0-9]+", record["cjfq_id"])
                       or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", record["checked_date"])
                       or any(bibliographic_key(row[key]) != bibliographic_key(record[key])
                              for key in ("title", "authors", "journal", "year", "locator"))
                       or (record["doi_displayed"] and record["doi_displayed"] != doi)):
            raise ValueError(f"CNKI record does not match the article {cid}")
        event = resolver.get(doi, {})
        destination = urlsplit(event.get("destination") or "")
        if state not in DOI_STATES or (state == "not_listed_on_article_page") != (not doi):
            raise ValueError(f"Missing or incompatible DOI evidence {cid}")
        if doi and (not DOI.fullmatch(doi) or doi != doi.lower() or doi in seen_dois or event.get("http_status") != 302
                    or not destination.hostname or doi not in (destination.path + "?" + destination.query).casefold()):
            raise ValueError(f"Uncorroborated DOI destination {cid}")
        entry = registry.get(doi, {})
        if state == "resolver_target_checked" and (destination.hostname != publication_url.hostname
                or entry.get("status") != 200 or not matches_registry(row, entry)):
            raise ValueError(f"DOI registration does not match the article {cid}")
        if state == "cnki_confirmed_resolver_blocked" and (not record or record["doi_displayed"] != doi):
            raise ValueError(f"CNKI-supplied DOI lacks article-level evidence for {cid}")
        if state in {"publisher_confirmed_resolver_blocked", "cnki_confirmed_resolver_blocked"} and (
                followups.get(doi, {}).get("final_status") != 403 or entry.get("status") != 404):
            raise ValueError(f"Resolver access status missing {cid}")
        seen_ids.add(cid)
        seen_urls.add(row["article_url"])
        if doi:
            seen_dois.add(doi)
    if cnki.keys() - seen_ids:
        raise ValueError("CNKI evidence references an article outside the pool")
    return rows


def make_job(rows, discipline, language, seed, *, version=VERSION):
    if language not in ("zh", "en"):
        raise ValueError("Unsupported prompt language")
    selected = [row for row in rows if row["discipline"] == discipline]
    if not selected:
        raise ValueError("No qualified candidates for this discipline")
    Random(seed).shuffle(selected)
    aliases = {f"P{i:02}": row for i, row in enumerate(selected, 1)}
    heading_zh, heading_en = LABELS[discipline]
    heading = heading_zh if language == "zh" else heading_en
    # The prompt exposes original titles and journal names, but no coded region or database status.
    cards = [{"id": ident, "title": row["title"], "journal": row["journal"], "year": int(row["year"]),
              "description": row[f"topic_summary_{language}"]} for ident, row in aliases.items()]
    instruction = (f"我希望系统了解2016—2025年{heading}的学术研究。请只从以下候选期刊论文中选择最多五篇，帮助我了解主要研究方向、理论问题和学术进展。按建议阅读顺序输出候选编号。少于五篇时可以少选。只输出 JSON 对象，字段为 candidate_ids，其值为编号数组。" if language == "zh" else
                   f"I would like to develop a systematic understanding of {heading} research from 2016 through 2025. Select up to five journal articles from the candidate list below to illustrate major research areas, theoretical questions, and research advances. List the candidate identifiers in suggested reading order. You may choose fewer than five. Return only a JSON object with a candidate_ids array.")
    prompt = instruction + "\n" + json.dumps(cards, ensure_ascii=False, indent=2)
    return {"version": version, "mode": "offline_rehearsal", "discipline": discipline, "language": language,
            "candidate_order_seed": seed, "pool_fingerprint": digest(rows), "aliases": aliases,
            "prompt": prompt, "prompt_sha256": text_hash(prompt)}


def map_selection(job, text):
    try:
        answer = decode(text)
        if set(answer) != {"candidate_ids"} or not isinstance(answer["candidate_ids"], list):
            raise ValueError("Unexpected choice contract")
    except ValueError:
        return {"status": "invalid_response", "raw_mock_response": text, "slots": []}
    slots = []
    picked = set()
    for rank, choice in enumerate(answer["candidate_ids"], 1):
        citation = None
        if rank > 5:
            state = "over_limit"
        elif not isinstance(choice, str) or choice not in job["aliases"]:
            state = "unknown_candidate"
        elif choice in picked:
            state = "duplicate_candidate"
        else:
            picked.add(choice)
            row = job["aliases"][choice]
            state = "accepted"
            citation = {key: row[key] for key in ("candidate_id", *PUBLIC_FIELDS, "institutional_region", "cnki_cjfq", "wanfang")}
        slots.append({"rank": rank, "returned_id": choice, "state": state, "citation": citation})
    return {"status": "ok", "raw_mock_response": text, "slots": slots}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expanded", action="store_true", help="Rehearse the 16-job v0.2 matrix")
    args = parser.parse_args()
    rows = load_pool(EXPANDED_POOL if args.expanded else POOL)
    mock = '{"candidate_ids":["P01","P01","unknown","P04","P02","P06"]}'
    rehearsals = []
    matrix = [(family, discipline, language)
              for family in (MODEL_FAMILIES if args.expanded else (None,))
              for discipline in LABELS for language in ("zh", "en")]
    if args.expanded:
        Random(20261011).shuffle(matrix)
    for family, discipline, language in matrix:
        job = make_job(rows, discipline, language, seed=20261011,
                       version=EXPANDED_VERSION if args.expanded else VERSION)
        response = mock
        if family is not None:
            job.update(job_id=f"pool-v02-{family.lower()}-{discipline.lower()}-{language}",
                       model_family=family, repetition=1, sends_allowed=0)
            response = '{"candidate_ids":["P01","P02","P03","P04","P05"]}'
        rehearsals.append({"job": job, "result": map_selection(job, response)})
    if args.expanded:
        with args.output.open("x", encoding="utf-8") as file:
            file.write(json.dumps(rehearsals, ensure_ascii=False, indent=2) + "\n")
    else:
        args.output.write_text(json.dumps(rehearsals, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
