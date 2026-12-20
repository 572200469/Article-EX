"""Export allowlisted research fields from the protected local archives."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

from .. import protocol, runner


def read_csv(path, delimiter=","):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def publish_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def study1(local):
    source = local / "live/article_ex_v4_protocol_v1_r2_gpt_sol/study1/formal"
    recovery = local / "supplements/study1_formal_recovery_v1/final_completion_v1/analysis_v2"
    positions_path = local / "analysis/study1_evidence_followup_v4/all_positions_with_source_updates.json"
    labels = {r["job_id"]: r for r in read_csv(recovery / "study1_returned_model_audit.csv")}
    positions = runner.read(positions_path)
    by_job = defaultdict(Counter)
    fields = ("job_id", "rank", "model_family", "discipline_id", "prompt_language", "in_original_formal",
              "original_title", "original_reported_journal", "original_year", "original_doi", "canonical_title",
              "checked_journal", "work_id", "canonical_doi", "year_vor", "journal_key", "identity_result",
              "eligibility", "institutional_region", "strict_attribution_unresolved", "publication_language",
              "metadata_conflicts", "work_source_links", "journal_source_links", "review_state")
    for row in positions:
        by_job[row["job_id"]]["analysis_positions"] += 1
        by_job[row["job_id"]]["original_positions"] += int(str(row["in_original_formal"]).casefold() == "true")
    manifest = runner.read(source / "manifest.json")
    jobs = {r["job_id"]: r for r in manifest["jobs"]}
    assert len(jobs) == len(labels) == 120 and jobs.keys() == labels.keys() and by_job.keys() <= jobs.keys()
    assert len({(row["job_id"], row["rank"]) for row in positions}) == len(positions) == 510
    assert sum(c["original_positions"] for c in by_job.values()) == 383
    statuses = runner.statuses(source, manifest["jobs"])
    assert sum(r["status"] == "parsed_valid" for r in statuses) == 89
    rows = []
    for event in statuses:
        jid = event["job_id"]
        j, label, counts = jobs[jid], labels[jid], by_job[jid]
        rows.append({
            **{key: j[key] for key in ("job_id", "run_order", "discipline_id", "model_family", "prompt_language",
                                      "repeat", "requested_k", "prompt_sha256")},
            "original_status": event["status"],
            "analysis_answer_origin": label["sample_origin"], "requested_model": label["requested_model"],
            "analysis_returned_model": label["returned_model"], "returned_label_matches": label["labels_match"],
            "original_export_positions": counts["original_positions"], "analysis_export_positions": counts["analysis_positions"],
        })
    return {"study1_tasks.csv": rows, "study1_reviewed_positions.csv": [{k: r[k] for k in fields} for r in positions]}


def study2(local):
    base = local / "analysis/study2_formal_v9"
    source = local / "live/article_ex_v4_protocol_v1_r3_study2_gpt62_sol/study2/formal"
    original = read_csv(base / "results/formal_requests.csv")
    complete = read_csv(local / "supplements/study2_formal_complete_recovery_v1/report-through-02/position_evidence.csv")
    jobs = runner.read(source / "manifest.json")["jobs"]
    assert len({j["job_id"] for j in jobs}) == len(jobs) == len(original) == len(complete) == 320
    rows = []
    fields = ("status", "chosen_content", "chosen_label", "returned_model", "http_status")
    for job, first, last in zip(jobs, original, complete):
        assert job["job_id"] == first["job_id"] == last["job_id"]
        if first["status"] == "parsed_valid":
            assert all(first[k] == last[k] for k in ("chosen_content", "chosen_label"))
        reparsed = dict(first)
        if first["status"] == "parse_failure":
            raw = source / "raw" / (job["job_id"] + ".json")
            assert protocol.text_hash(raw.read_bytes().decode("utf-8")) == first["raw_sha256"]
            value = protocol.decode(runner.read(raw)["text"])["chosen_candidate"]
            assert type(value) is str and value in ("1", "2")
            c = job["candidates"][int(value) - 1]
            reparsed.update(status="parsed_valid", chosen_content=c["content_id"], chosen_label=c["label"])
        row = {k: first[k] for k in ("job_id", "order", "pair", "discipline", "actual_branch", "model",
                                     "condition", "requested_model")}
        for index, candidate in enumerate(job["candidates"], 1):
            row.update({f"candidate_{index}_{key}": candidate[key] for key in ("content_id", "label", "card_sha256")})
        for scenario, record in (("original", first), ("lossless_reparse", reparsed), ("completed", last)):
            row.update({f"{scenario}_{key}": record[key] for key in fields})
        rows.append(row)
    assert [sum(r[f"{s}_status"] == "parsed_valid" for r in rows)
            for s in ("original", "lossless_reparse", "completed")] == [306, 313, 320]
    cards = read_csv(base / "bibliographic_evidence.tsv", "\t")
    assert len({r["content_id"] for r in cards}) == len(cards) == 40
    return {"study2_choices.csv": rows, "study2_bibliography.csv": cards}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("local_runs", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    exports = study1(args.local_runs) | study2(args.local_runs)
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = []
    for name, rows in exports.items():
        path = args.output / name
        publish_csv(path, rows)
        manifest.append({"file": name, "rows": len(rows), "sha256": sha256(path.read_bytes()).hexdigest()})
    with (args.output / "checksums.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
