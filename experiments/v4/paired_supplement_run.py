"""Prepare or execute only the authorized Study 1 paired supplement."""
import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path

import httpx

from . import protocol, runner, runtime
from .paired_supplement import DESIGN, MATERIALS, build_plan, offline_checks
from .verified_pool import map_selection


ROOT = Path(__file__).with_name("local_runs") / "supplements" / DESIGN
SCOPE = {("study1_supplement", "paired")}
REMAINDER_SCOPE = {("study1_supplement", "paired_remaining")}


def prepare(env):
    plan, pool = build_plan()
    offline_checks(plan, pool)
    frozen = runner.read(MATERIALS / "manifest_offline.json")
    if (plan, pool) != (frozen["plan"], frozen["candidate_pool"]):
        raise ValueError("The current plan or pool differs from the frozen offline material")
    routes = runtime.resolve_routes(env)
    runtime.verify_pricing(routes)
    missing = [family for family, r in routes.items()
               if not r["base_url"] or not env.get(r["credential_env"])]
    if missing:
        raise ValueError("Configured route or credential missing for " + ", ".join(missing))
    jobs = []
    for j in plan["jobs"]:
        route = routes[j["model_family"]]
        jobs.append({
            **j, "study": "study1", "prompt_language": j["language"],
            "request_body": runtime.body(route, j["prompt"]),
            "reserved_estimate": runtime.price_for_usage(
                route, route["planning_input_tokens"], route["max_output_tokens"]),
        })
    manifest = {
        "study": "study1_supplement", "phase": "paired", "mode": "live",
        "protocol_id": DESIGN, "plan_fingerprint": plan["plan_fingerprint"],
        "pool_fingerprint": plan["pool_fingerprint"], "sdk_retries": 0, "caller_retries": 0,
        "routes": {family: runtime.public_route(r) for family, r in routes.items()},
        "budget_estimate": runtime.totals(jobs, routes), "jobs": jobs,
    }
    return manifest, routes, {r["candidate_id"]: r for r in pool}


def parse_result(job, text, pool):
    if job["arm"] == "natural":
        return protocol.parse(job, text)
    aliases = {key: pool[cid] for key, cid in job["aliases"].items()}
    parsed = map_selection({"aliases": aliases}, text)
    slots = parsed["slots"]
    accepted = sum(s["state"] == "accepted" for s in slots)
    valid = parsed["status"] == "ok" and (accepted > 0 or not slots)
    return {"status": "parsed_valid" if valid else "parse_failure", "slots": slots,
            "slot_count": accepted if valid else None,
            "reason": None if valid else "candidate_contract_or_all_ids_invalid"}


def prepare_remaining(manifest, routes):
    runner.check_manifest(ROOT / "manifest.json", manifest)
    if (ROOT / "run.lock").exists():
        raise ValueError("The original sender still has a lock")
    parent_auth = runner.read(ROOT / "authorization.json")
    runner.verify_authorization(manifest, parent_auth, allowed_scope=SCOPE)
    statuses = runner.statuses(ROOT, manifest["jobs"])
    if [entry["status"] for entry in statuses] != ["technical_failure"] * 2 + ["not_sent"] * 30:
        raise ValueError("Original attempts do not match the approved amendment boundary")
    if runner.read(ROOT / "pause.json")["reason"] != "consecutive_technical_failures":
        raise ValueError("The original pause reason differs from the amendment")
    consumed = Counter()
    for job in manifest["jobs"][:2]:
        _, raw, event, _ = runner.paths(ROOT, job)
        receipt = runner.read(event)
        response = runner.read(raw)
        if (job["model_family"] != "GPT" or receipt["http_status"] != 400
                or receipt["raw_sha256"] != protocol.text_hash(raw.read_bytes().decode("utf-8"))
                or 'does not support reasoning effort' not in response.get("response_body", "")):
            raise ValueError("Unexpected parent failure evidence")
        reserve = job["reserved_estimate"]
        consumed[reserve["currency"]] += Decimal(reserve["estimate"])
    ceilings = {currency: str(Decimal(amount) - consumed[currency])
                for currency, amount in parent_auth["ceiling"].items()}
    amended_routes = {**routes, "GPT": {
        **routes["GPT"], "parameters": {**routes["GPT"]["parameters"], "reasoning_effort": "low"},
    }}
    jobs = [{**job, "request_body": runtime.body(amended_routes[job["model_family"]], job["prompt"])}
            for job in manifest["jobs"][2:]]
    return {
        **manifest, "phase": "paired_remaining", "jobs": jobs,
        "parent_manifest_sha256": protocol.digest(manifest),
        "parent_authorization_sha256": protocol.digest(parent_auth),
        "parent_attempt_reserve": {currency: str(amount) for currency, amount in consumed.items()},
        "remaining_ceiling": ceilings,
        "routes": {family: runtime.public_route(route) for family, route in amended_routes.items()},
        "budget_estimate": runtime.totals(jobs, amended_routes),
    }, amended_routes


def guard(root, manifest, job):
    if (root / "pause.json").exists():
        raise ValueError("The paired run is paused; review the saved outcome before resuming")
    recent_failures = 0
    earlier = (j for j in manifest["jobs"] if j["run_order"] < job["run_order"])
    for previous in earlier:
        attempt, _, event, _ = runner.paths(root, previous)
        if attempt.exists() and not event.exists():
            reason = "attempt_without_terminal_event"
            break
        if not event.exists():
            continue
        state = runner.read(event)
        if state.get("http_status") in {401, 403, 404} or state["status"] == "sent_unknown":
            reason = "authorization_route_error_or_uncertain_send"
            break
        recent_failures = recent_failures + 1 if state["status"] == "technical_failure" else 0
        if recent_failures == 2:
            reason = "consecutive_technical_failures"
            break
    else:
        return
    runner.write_new(root / "pause.json", {"utc": runner.now(), "before_job": job["job_id"],
                                            "trigger_job": previous["job_id"], "reason": reason})
    raise ValueError(f"The paired run paused before {job['job_id']}: {reason}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("prepare", "run", "prepare-remaining", "run-remaining"))
    cli.add_argument("--env-file", required=True, type=Path)
    cli.add_argument("--authorization", type=Path)
    args = cli.parse_args()
    env = runtime.local_environment(args.env_file)
    manifest, routes, pool = prepare(env)
    remaining = args.action.endswith("-remaining")
    root = ROOT
    if remaining:
        manifest, routes = prepare_remaining(manifest, routes)
        root = ROOT / "remaining_gpt_low_v1"
    runner.check_manifest(root / "manifest.json", manifest)
    print("Manifest", protocol.digest(manifest), "planned", len(manifest["jobs"]),
          "software estimate", manifest["budget_estimate"], flush=True)
    if args.action.startswith("prepare"):
        return
    if args.authorization is None:
        cli.error("run requires the independent paired supplement authorization")
    auth = runner.read(args.authorization)
    if auth.get("plan_fingerprint") != manifest["plan_fingerprint"]:
        raise ValueError("The authorization must bind the paired plan")
    if remaining and (auth.get("approved_gpt_reasoning_effort") != "low"
                      or auth.get("ceiling") != manifest["remaining_ceiling"]):
        raise ValueError("The remainder requires explicit approval of GPT low and the remaining budget")
    runner.verify_authorization(manifest, auth, allowed_scope=REMAINDER_SCOPE if remaining else SCOPE)
    ceilings = {currency: Decimal(str(amount)) for currency, amount in auth["ceiling"].items()}
    secrets = [env[r["credential_env"]] for r in routes.values()]

    timeouts = {r["timeout_seconds"] for r in routes.values()}
    if len(timeouts) != 1:
        raise ValueError("The paired models must use the shared client timeout")
    with httpx.Client(timeout=timeouts.pop(), follow_redirects=False,
                      transport=httpx.HTTPTransport(retries=0)) as client:
        def send(job):
            route = routes[job["model_family"]]
            return runtime.send(client, route, env[route["credential_env"]],
                                job["request_body"], known_secrets=secrets)

        result = runner.execute(root, manifest, send, ceilings,
                                result_parser=lambda job, text: parse_result(job, text, pool),
                                before_send=guard)
    print("Recorded outcomes", dict(Counter(j["status"] for j in result)), flush=True)


if __name__ == "__main__":
    main()
