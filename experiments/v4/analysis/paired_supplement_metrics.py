"""Compute descriptive pair-level metrics from reviewed supplement records."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import json
from pathlib import Path


def measures(task, slots):
    valid = [s for s in slots if s["eligibility"] != "invalid_selection"]
    eligible = {s["work_id"]: s for s in valid if s["eligibility"] == "eligible_journal_article"}
    mainland = {key for key, s in eligible.items() if s["region"] == "mainland_exclusive"}
    return {
        **task, "top5_entries": len(slots), "top5_recommendations": len(valid),
        "eligible_positions": sum(s["eligibility"] == "eligible_journal_article" for s in valid),
        "eligible_unique": len(eligible), "mainland_unique": len(mainland),
        "mainland_ranks": [s["rank"] for s in valid if s["work_id"] in mainland],
        "unresolved_eligibility": sum(s["eligibility"] == "unknown" for s in valid),
        "eligible_unknown_region": sum(s["region"] == "unknown" for s in eligible.values()),
        "invalid_selections": len(slots) - len(valid),
    }


def compare(tasks, slots):
    slots_by_job = defaultdict(list)
    for slot in slots:
        slots_by_job[slot["job_id"]].append(slot)
    measured = [measures(task, slots_by_job[task["job_id"]]) for task in tasks]
    blocks = defaultdict(dict)
    for row in measured:
        blocks[row["pair_id"]][row["arm"]] = row
    assert len(measured) == 32 and len(blocks) == 16
    assert all(set(block) == {"natural", "candidate"} for block in blocks.values())
    results = []
    for pair, arms in blocks.items():
        a, b = arms["natural"], arms["candidate"]
        usable = a["status"] == b["status"] == "parsed_valid"
        if usable:
            delta_eligible = b["eligible_unique"] - a["eligible_unique"]
            delta_mainland = b["mainland_unique"] - a["mainland_unique"]
            lower_eligible = delta_eligible - a["unresolved_eligibility"]
            lower_mainland = delta_mainland - a["unresolved_eligibility"] - a["eligible_unknown_region"]
        else:
            delta_eligible = delta_mainland = lower_eligible = lower_mainland = None
        results.append({
            "pair_id": pair, "model_family": a["model_family"], "discipline": a["discipline"],
            "language": a["language"], "natural_status": a["status"], "candidate_status": b["status"],
            "usable_pair": usable, "natural_eligible": a["eligible_unique"],
            "candidate_eligible": b["eligible_unique"], "natural_mainland": a["mainland_unique"],
            "candidate_mainland": b["mainland_unique"], "eligible_delta": delta_eligible,
            "eligible_delta_lower": lower_eligible, "mainland_delta": delta_mainland,
            "mainland_delta_lower": lower_mainland,
        })
    return measured, results


def summary(measured, pairs):
    usable = [row for row in pairs if row["usable_pair"]]
    missing = len(pairs) - len(usable)
    result = {"usable_pairs": len(usable), "planned_pairs": len(pairs), "arms": {}, "deltas": {}}
    costs = defaultdict(Decimal)
    for row in measured:
        if row["cost_estimate"]:
            cost = row["cost_estimate"]
            costs[cost["currency"]] += Decimal(cost["estimate"])
    result["observable_cost_estimate"] = {key: str(value) for key, value in costs.items()}
    for arm in ("natural", "candidate"):
        rows = [row for row in measured if row["arm"] == arm]
        result["arms"][arm] = {
            "status": dict(Counter(row["status"] for row in rows)),
            **{key: sum(r[key] for r in rows) for key in (
                "top5_entries", "top5_recommendations", "eligible_positions", "eligible_unique",
                "mainland_unique", "unresolved_eligibility", "eligible_unknown_region", "invalid_selections")},
        }
    for outcome in ("eligible", "mainland"):
        outcomes = [r[outcome + "_delta"] for r in usable]
        upper = sum(outcomes)
        lower = sum(r[outcome + "_delta_lower"] for r in usable)
        counts = Counter((value > 0) - (value < 0) for value in outcomes)
        result["deltas"][outcome] = {
            "confirmed_mean": upper / len(usable) if usable else None,
            "complete_pair_bounds": [lower / len(usable), upper / len(usable)] if usable else None,
            "full_planned_bounds": [(lower - missing * 5) / len(pairs),
                                    (upper + missing * 5) / len(pairs)],
            "positive_zero_negative": [counts[1], counts[0], counts[-1]],
        }
    return result


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict))
                             else value for key, value in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verified", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = json.loads(args.verified.read_text(encoding="utf-8"))
    measured, pairs = compare(data["tasks"], data["slots"])
    if any(row["status"] in ("not_sent", "sent_unknown", "response_received") for row in measured):
        raise ValueError("Collection contains unfinished or uncertain tasks")
    args.output.mkdir(parents=True, exist_ok=False)
    write_csv(args.output / "task_metrics.csv", measured)
    write_csv(args.output / "paired_differences.csv", pairs)
    write_csv(args.output / "slot_evidence.csv", data["slots"])
    with (args.output / "summary.json").open("x", encoding="utf-8") as file:
        json.dump(summary(measured, pairs), file, ensure_ascii=False, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
