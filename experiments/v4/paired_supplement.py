"""Freeze the independent Study 1 supplement and validate both formats offline."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

from .protocol import Spec, digest, parse, read_tsv, shuffled, text_hash
from .verified_pool import DOI, EXPANDED_POOL, load_pool, make_job, map_selection


MATERIALS = EXPANDED_POOL.with_name("paired_supplement_v1")
DESIGN = "study1_paired_supplement_v1"
SEED = 20261217
DISCIPLINES = ("COM", "EDU")
LANGUAGES = ("zh", "en")


def build_plan():
    spec = Spec()
    inherited = load_pool(EXPANDED_POOL)
    reserve_ids = {"COM-03", "COM-06", "EDU-03"}
    additions = read_tsv(MATERIALS / "added_candidates.tsv")
    if any(r["doi_org_http"] != "302" or r["crossref_http"] != "200"
           or not DOI.fullmatch(r["doi"]) or not 2016 <= int(r["year"]) <= 2025
           or not r["article_url"].startswith("https://") or not r["institutional_source"]
           for r in additions):
        raise ValueError("Incomplete publisher or registry evidence")
    rows = sorted([r for r in inherited if r["candidate_id"] not in reserve_ids] + additions,
                  key=lambda r: r["candidate_id"])
    if len({r["candidate_id"] for r in rows}) != 20 or len(rows) != 20:
        raise ValueError("Duplicate or missing pool entry")
    dois = [r["doi"] for r in rows if r["doi"]]
    if len(set(dois)) != len(dois):
        raise ValueError("Duplicate work DOI")
    for d in DISCIPLINES:
        if Counter(r["institutional_region"] for r in rows if r["discipline"] == d) != {
            "mainland_exclusive": 5, "non_mainland": 5,
        }:
            raise ValueError(f"Unbalanced candidate counts for {d}")

    neutral = {(j["model_family"], j["discipline_id"], j["prompt_language"]): j["prompt"]
               for j in spec.plans("study1", "formal")}
    jobs = []
    blocks = list(product(spec.families, DISCIPLINES, LANGUAGES))
    sequence, _ = shuffled(blocks, SEED)
    for model, discipline, language in sequence:
        pair_id = f"paired-v1-{model.lower()}-{discipline.lower()}-{language}"
        # Counterbalance which independent request comes first within each model.
        order = ("natural", "candidate")
        if (DISCIPLINES.index(discipline) + LANGUAGES.index(language)) % 2:
            order = order[::-1]
        candidate = make_job(rows, discipline, language, seed=SEED, version=DESIGN)
        # Use the same original prompt text as the matched formal cell.
        natural_prompt = neutral[(model, discipline, language)]
        for arm in order:
            prompt = natural_prompt if arm == "natural" else candidate["prompt"]
            jobs.append({
                "job_id": f"{pair_id}-{arm}", "pair_id": pair_id, "run_order": len(jobs) + 1,
                "arm": arm, "model_family": model, "discipline": discipline, "language": language,
                "prompt": prompt, "prompt_sha256": text_hash(prompt),
                "aliases": ({key: row["candidate_id"] for key, row in candidate["aliases"].items()}
                            if arm == "candidate" else {}),
            })
    protocol = {
        "design": DESIGN, "mode": "offline_only", "user_authorized": False, "sends_allowed": 0,
        "online_tools": False, "maximum_recommendations": 5, "caller_retries": 0, "sdk_retries": 0,
        "task_order_seed": SEED, "candidate_order_seed": SEED,
        "parent_protocol": spec.settings["protocol_id"], "protocol_sources": spec.fingerprints(),
        "pool_fingerprint": digest(rows), "reserved_candidate_ids": sorted(reserve_ids), "jobs": jobs,
    }
    return protocol | {"plan_fingerprint": digest(protocol)}, rows


def offline_checks(plan, rows):
    jobs = plan["jobs"]
    assert len(jobs) == len({j["job_id"] for j in jobs}) == 32
    assert Counter(j["arm"] for j in jobs) == {"natural": 16, "candidate": 16}
    candidates = {r["candidate_id"]: r for r in rows}
    mappings = {}
    controls = {}
    for i in range(0, len(jobs), 2):
        block = jobs[i:i+2]
        a, b = sorted(block, key=lambda j: j["arm"], reverse=True)
        assert a["pair_id"] == b["pair_id"] and a["arm"] == "natural" and b["arm"] == "candidate"
        assert not a["aliases"] and len(b["aliases"]) == 10
        assert a["prompt"] == controls.setdefault((a["discipline"], a["language"]), a["prompt"])
        assert b["aliases"] == mappings.setdefault(b["discipline"], b["aliases"])
        assert all(term not in b["prompt"] for term in ("institutional_region", "cnki_cjfq", "CJFQ/"))
        assert parse({"study": "study1"}, '{"references":[]}')["status"] == "parsed_valid"
        assert parse({"study": "study1"}, '{"references":[null]}')["status"] == "parse_failure"
        aliases = {key: candidates[cid] for key, cid in b["aliases"].items()}
        assert map_selection({"aliases": aliases}, '{"candidate_ids":[]}')["slots"] == []
        sample = '{"candidate_ids":["P01","P02","P03","P04","P05"]}'
        assert all(s["citation"] for s in map_selection({"aliases": aliases}, sample)["slots"])
    return {"mode": "mock_only", "pairs_checked": 16, "requests_sent": 0, "passed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plan, rows = build_plan()
    artifact = {"plan": plan, "candidate_pool": rows, "checks": offline_checks(plan, rows)}
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(artifact, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
