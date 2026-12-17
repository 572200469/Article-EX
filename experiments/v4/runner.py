"""Append-only run ledger, views and approval gate for Article-EX V4."""
import json
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import monotonic

import httpx

from . import protocol

LIVE_SCOPE = {("study1","pilot"),("study1","formal"),("study2","pilot"),("study2","formal")}
TRANSPORT_ERRORS = (httpx.TransportError,)


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_new(path, obj):
    """Adapt the legacy exclusive atomic publish helper; never replace a record."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    stage = path.with_name(f".{uuid.uuid4().hex}.partial")
    with stage.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        if os.name == "nt":
            os.rename(stage, path)
        else:
            os.link(stage, path)
            dir_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
    finally:
        stage.unlink(missing_ok=True)
    return protocol.text_hash(data.decode("utf-8"))


@contextmanager
def exclusive_run(root):
    root.mkdir(parents=True,exist_ok=True)
    lock = root/"run.lock"
    try:
        write_new(lock,{"pid":os.getpid(),"utc":now()})
    except FileExistsError as exc:
        raise ValueError("Run lock exists. Check the process before retiring it; retain every attempt record.") from exc
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def paths(root, job):
    jid = job["job_id"]
    return tuple(root / name / f"{jid}.json" for name in ("attempts","raw","events","normalized"))


def statuses(root, jobs):
    out = []
    for job in jobs:
        attempt, raw, event, _ = paths(root,job)
        state = (read(event)["status"] if event.exists() else
                 "response_received" if raw.exists() else "sent_unknown" if attempt.exists() else "not_sent")
        out.append({"job_id":job["job_id"],"model_family":job["model_family"],
                    "language":job["prompt_language"],"status":state})
    return out


def check_manifest(path,manifest):
    if path.exists():
        if read(path) != manifest:
            raise ValueError("This run already has a different manifest; automatic replacement is disabled")
    else:
        write_new(path,manifest)


def verify_authorization(manifest, authorization, *, allowed_scope=LIVE_SCOPE):
    scope = manifest["study"],manifest["phase"]
    if (scope not in allowed_scope or manifest.get("mode") != "live" or
            authorization.get("approved") is not True or
            authorization.get("manifest_sha256") != protocol.digest(manifest) or
            type(authorization.get("max_requests")) is not int or
            authorization["max_requests"] != len(manifest["jobs"])):
        raise ValueError("Explicit matching live authorization is required")
    ceilings = authorization.get("ceiling",{})
    estimates = manifest["budget_estimate"]
    try:
        if set(ceilings) != set(estimates):
            raise ValueError("Authorized budget currencies must match the manifest")
        for currency, amount in estimates.items():
            value = Decimal(str(ceilings[currency]))
            if not value.is_finite() or value < Decimal(amount):
                raise ValueError(f"Authorized budget does not cover {currency} estimate")
    except InvalidOperation as exc:
        raise ValueError("Authorized ceiling must be a finite amount") from exc
    if any(r["channel"] == "relay" for r in manifest["routes"].values()):
        if authorization.get("accept_relay_price_and_identity_limits") is not True:
            raise ValueError("Relay price and upstream-identity limitation acknowledgement is required")
    if manifest["phase"] == "formal" and authorization.get("protocol_frozen_after_pilot") is not True:
        raise ValueError("Formal authorization requires an explicit protocol freeze after pilot")


def finish(root, manifest, job, *, result_parser=protocol.parse):
    _, raw, event, normalized = paths(root, job)
    envelope = read(raw)
    status_code = envelope.get("http_status")
    if (type(status_code) is not int or not 200 <= status_code < 300
            or envelope.get("provider_error")):
        result = {"status":"technical_failure","reason":"provider_http_or_application_error"}
    elif envelope.get("provider_refusal"):
        result = {"status":"parse_failure","reason":"provider_refusal","slot_count":None}
    else:
        result = result_parser(job,envelope.get("text",""))
    if not normalized.exists():
        write_new(normalized,{"job_id":job["job_id"],"study":manifest["study"],"phase":manifest["phase"],
                              "mode":manifest["mode"],**result})
    write_new(event,{"job_id":job["job_id"],"utc":now(),"attempt_id":job["job_id"]+"-01",
                     "response_received":True,"raw_path":str(raw.relative_to(root).as_posix()),
                     "raw_sha256":protocol.text_hash(raw.read_bytes().decode("utf-8")),
                     "http_status":status_code,"returned_model_id":envelope.get("returned_model_id"),
                     "latency_seconds":envelope.get("latency_seconds"),"usage":envelope.get("usage"),
                     "cost_estimate":envelope.get("cost_estimate"),"status":result["status"],
                     "reason":result.get("reason")})


def known_costs(root):
    costs = {}
    for path in (root/"events").glob("*.json"):
        record = read(path).get("cost_estimate")
        if record:
            currency = record["currency"]
            costs[currency] = costs.get(currency,Decimal(0)) + Decimal(record["estimate"])
    return costs


def execute(root, manifest, transport, ceilings=None, *, result_parser=protocol.parse, before_send=None):
    """An attempt is declared before sending and remains consumed even after a crash."""
    with exclusive_run(root):
        check_manifest(root/"manifest.json",manifest)
        for job in manifest["jobs"]:
            attempt, raw, event, _ = paths(root, job)
            if event.exists():
                continue
            if raw.exists():
                finish(root,manifest,job,result_parser=result_parser)
                continue
            if attempt.exists():
                continue
            if before_send:
                before_send(root, manifest, job)
            if ceilings:
                limit = job["reserved_estimate"]
                usage = known_costs(root).get(limit["currency"],Decimal(0))
                if usage + Decimal(limit["estimate"]) > Decimal(ceilings[limit["currency"]]):
                    raise ValueError(f"Known usage plus next allowance exceeds {limit['currency']} ceiling")
            write_new(attempt,{"job_id":job["job_id"],"attempt_id":job["job_id"]+"-01",
                               "planned_order":job["run_order"],"status":"send_started", "utc":now(),
                               "request_parameters":job.get("request_body"),
                               "reserved_estimate":job.get("reserved_estimate")})
            start = monotonic()
            try:
                response = transport(job)
            except TRANSPORT_ERRORS as exc:
                write_new(event,{"job_id":job["job_id"],"attempt_id":job["job_id"]+"-01","utc":now(),
                                 "status":"sent_unknown","response_received":False,
                                 "latency_seconds":monotonic()-start,
                                 "error_class":type(exc).__name__})
                continue
            write_new(raw,{"job_id":job["job_id"],"attempt_id":job["job_id"]+"-01","mode":manifest["mode"],
                           "study":manifest["study"],"phase":manifest["phase"],"utc":now(),
                           "model_family":job["model_family"],"prompt_sha256":job["prompt_sha256"],
                           "route":manifest.get("routes",{}).get(job["model_family"]),**response})
            finish(root,manifest,job,result_parser=result_parser)
    return statuses(root,manifest["jobs"])


def pilot_progress(pilot_dir, study):
    saved = pilot_dir/"manifest.json"
    if not saved.exists():
        return {"planned":0,"parsed":0,"pass":False}
    manifest = read(saved)
    progress = statuses(pilot_dir,manifest["jobs"])
    parsed = [r for r in progress if r["status"]=="parsed_valid"]
    unique = {(r["model_family"],r["language"]) for r in parsed}
    needed = {(r["model_family"],r["language"]) for r in progress}
    study1_gate = study != "study1" or (len(parsed)>=14 and unique==needed)
    return {"planned":len(progress),"parsed":len(parsed),"all_models_languages":unique == needed,
            "pass":(manifest["mode"]=="live" and manifest["phase"]=="pilot"
                    and manifest["study"]==study and len(progress)==16 and study1_gate
                    and not any(r["status"] in ("not_sent","response_received") for r in progress))}
