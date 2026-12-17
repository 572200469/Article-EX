import pytest

from experiments.v4 import protocol, runner
from experiments.v4.paired_supplement import build_plan, offline_checks
from experiments.v4 import paired_supplement_run as paired_run
from experiments.v4.paired_supplement_run import SCOPE, guard, parse_result


def test_frozen_pairs_remain_offline_and_reuse_matching_candidate_ids():
    plan, pool = build_plan()
    assert plan["sends_allowed"] == 0
    assert not plan["user_authorized"]
    assert offline_checks(plan, pool)["pairs_checked"] == 16
    candidate = next(j for j in plan["jobs"] if j["arm"] == "candidate")
    result = parse_result(candidate, '{"candidate_ids":["P01","P01","P11"]}',
                          {row["candidate_id"]: row for row in pool})
    assert result["slot_count"] == 1
    assert [slot["state"] for slot in result["slots"]] == [
        "accepted", "duplicate_candidate", "unknown_candidate",
    ]


def test_paired_approval_cannot_pass_the_generic_gate():
    manifest = {"study": "study1_supplement", "phase": "paired", "mode": "live",
                "jobs": [{}] * 32, "budget_estimate": {"CNY": "2.126644"},
                "routes": {"GPT": {"channel": "relay"}}}
    auth = {"approved": True, "manifest_sha256": protocol.digest(manifest), "max_requests": 32,
            "ceiling": {"CNY": "2.50"}, "accept_relay_price_and_identity_limits": True}
    with pytest.raises(ValueError, match="matching live authorization"):
        runner.verify_authorization(manifest, auth)
    runner.verify_authorization(manifest, auth, allowed_scope=SCOPE)
    with pytest.raises(ValueError, match="Relay price"):
        runner.verify_authorization(manifest, {**auth, "accept_relay_price_and_identity_limits": False},
                                    allowed_scope=SCOPE)


def test_guard_stops_before_third_transport_failure_and_resume(tmp_path):
    jobs = [{"job_id": f"case-{n}", "run_order": n, "model_family": "GPT", "prompt_language": "zh",
             "prompt_sha256": "0" * 64} for n in range(1, 4)]
    manifest = {"study": "study1_supplement", "phase": "paired", "mode": "mock", "jobs": jobs}
    calls = []

    def transport(job):
        calls.append(job["job_id"])
        return {"http_status": 524}

    with pytest.raises(ValueError, match="consecutive_technical_failures"):
        runner.execute(tmp_path, manifest, transport, before_send=guard)
    with pytest.raises(ValueError, match="is paused"):
        runner.execute(tmp_path, manifest, transport, before_send=guard)
    assert calls == ["case-1", "case-2"]
    attempt, _, _, _ = runner.paths(tmp_path, jobs[-1])
    assert not attempt.exists()


def test_remainder_reserves_both_failed_attempts_and_amends_only_unsent_gpt(monkeypatch, tmp_path):
    from experiments.v4 import runtime

    monkeypatch.setattr(paired_run, "ROOT", tmp_path)
    routes = runtime.load_template()
    jobs = []
    for order in range(1, 33):
        family = "GPT" if order <= 8 else "Claude"
        route = routes[family]
        jobs.append({
            "job_id": f"j{order}", "run_order": order, "model_family": family,
            "prompt": str(order), "prompt_language": "zh",
            "request_body": runtime.body(route, str(order)),
            "reserved_estimate": runtime.price_for_usage(route, 2048, 4096),
        })
    manifest = {"study": "study1_supplement", "phase": "paired", "mode": "live", "jobs": jobs,
                "routes": routes, "budget_estimate": runtime.totals(jobs, routes)}
    runner.write_new(tmp_path / "manifest.json", manifest)
    runner.write_new(tmp_path / "authorization.json", {
        "approved": True, "manifest_sha256": protocol.digest(manifest), "max_requests": 32,
        "ceiling": {"CNY": "10.00"}, "accept_relay_price_and_identity_limits": True,
    })
    runner.write_new(tmp_path / "pause.json", {"reason": "consecutive_technical_failures"})
    for job in jobs[:2]:
        attempt, raw, event, _ = runner.paths(tmp_path, job)
        runner.write_new(attempt, {"status": "send_started"})
        sha = runner.write_new(raw, {"response_body": "this model does not support reasoning effort"})
        runner.write_new(event, {"http_status": 400, "raw_sha256": sha, "status": "technical_failure"})

    amendment, _ = paired_run.prepare_remaining(manifest, routes)
    assert amendment["parent_attempt_reserve"] == {"CNY": "0.1277952"}
    assert amendment["remaining_ceiling"] == {"CNY": "9.8722048"}
    assert [job["job_id"] for job in amendment["jobs"]] == [job["job_id"] for job in jobs[2:]]
    for before, after in zip(jobs[2:], amendment["jobs"]):
        expected = dict(before["request_body"])
        if before["model_family"] == "GPT":
            expected["reasoning_effort"] = "low"
        assert after["request_body"] == expected
