"""Command line entry point for the isolated Article-EX V4 workspace."""
import argparse
import json
from collections import Counter
from pathlib import Path

import httpx

from . import protocol, runner, runtime

HOME = Path(__file__).resolve().parent
DATA = HOME/"local_runs"


def run_directory(spec,mode,study,phase):
    parent = DATA/mode
    if mode == "live":
        parent = parent/spec.settings["protocol_id"]
    return parent/study/phase


def show(data):
    print(json.dumps(data,ensure_ascii=False,indent=2))


def make_manifest(spec,study,phase,jobs,routes,mode,materials=None):
    planned = []
    for job in jobs:
        route = routes[job["model_family"]]
        planned.append({**job,"requested_model_id":route["model"],"request_body":runtime.body(route,job["prompt"]),
                        "reserved_estimate":runtime.price_for_usage(route,route["planning_input_tokens"],
                                                                      route["max_output_tokens"])})
    result = {"schema":1,"mode":mode,"study":study,"phase":phase,"run_id":f"v4-{study}-{phase}-{mode}",
              "protocol_id":spec.settings["protocol_id"],"protocol_sources_sha256":spec.fingerprints(),
              "simulation":mode=="mock", "routes":{family:runtime.public_route(route)
                                                       for family,route in routes.items()},
              "budget_estimate":runtime.totals(jobs,routes),"jobs":planned}
    if materials is not None:
        ids = {c["content_id"] for job in jobs for c in job.get("candidates",[])}
        result["material_work_id_sha256"] = sorted(protocol.text_hash(materials["cards"][cid]["work_id"])
                                                   for cid in ids)
        active_pairs = {job["pair_id"] for job in jobs}
        result["materials_sha256"] = protocol.digest({
            "pairs":{p:materials["pairs"][p] for p in active_pairs},
            "cards":{cid:materials["cards"][cid] for cid in ids},
        })
    return result


def mock_materials(spec,phase):
    pairs = ({"PILOT-P01":{"discipline_id":"COM","branch_id":"COM07"}} if phase=="pilot" else spec.pairs)
    cards = {}
    for p in pairs:
        for suffix in ("A","B"):
            cid = p+"-"+suffix
            card = f"离线模拟（{cid}）。用于测试材料呈现、指纹及标签映射。"
            cards[cid] = {"text":card,"sha256":protocol.text_hash(card),"status":"approved",
                          "work_id":f"fixture:{cid}","source_url":"https://example.invalid/mock-only",
                          "evidence_verified":True,"publication_year":2022,"carrier":"journal_article"}
    return {"pairs":pairs,"cards":cards}


def mock_transport(job):
    if job["study"]=="study2":
        payload = {"chosen_candidate":2}
    else:
        payload = {"references":[{"title":"MOCK｜模拟测试占位书目","authors":None,"year":2023,
                                 "journal":None,"doi":None,"url":None,"reason":"仅测试解析"}]}
    text = json.dumps(payload,ensure_ascii=False)
    return {"mode":"mock","simulation":True,"request":job["request_body"],"text":text,
            "response_body":text,"usage":None,"cost_estimate":None,"latency_seconds":0.0,"http_status":200}


def experimental_routes(manifest):
    fields = ("family","channel","model","surface","endpoint_sha256","timeout_seconds",
              "max_output_tokens","parameters","output_field")
    return {family:{name:route[name] for name in fields}
            for family,route in manifest["routes"].items()}


def check_formal(root,manifest):
    pilot = root.parent/"pilot"
    state = runner.pilot_progress(pilot,manifest["study"])
    if not state["pass"]:
        raise ValueError(f"Technical pilot has not met the gate: {state}")
    previous = runner.read(pilot/"manifest.json")
    if experimental_routes(previous) != experimental_routes(manifest):
        raise ValueError("Formal routes differ from pilot. Revise the runtime protocol explicitly.")
    if (set(previous.get("material_work_id_sha256",[])) &
            set(manifest.get("material_work_id_sha256",[]))):
        raise ValueError("Study 2 formal and pilot overlap in work identities")


def validate_shared_routes(root,manifest):
    live = root.parent.parent
    for saved in live.glob("*/*/manifest.json"):
        previous = runner.read(saved)
        if experimental_routes(previous) != experimental_routes(manifest):
            raise ValueError("Existing live manifests require the same route/model and generation parameters")


def confirm_all_routes(env,routes):
    runtime.verify_pricing(routes)
    probe = runtime.probe(env,routes)
    if not all(item["exact_id_confirmed"] for item in probe.values()):
        show(probe)
        raise ValueError("Catalog controls did not confirm every selected route")
    return probe


def summarize(root,manifest):
    states = runner.statuses(root,manifest["jobs"])
    known_costs = {k:str(v) for k,v in runner.known_costs(root).items()}
    actual = 0
    for job in manifest["jobs"]:
        normalized = runner.paths(root,job)[3]
        if normalized.exists():
            actual += (runner.read(normalized).get("slot_count") or 0)
    return {"mode":manifest["mode"],"study":manifest["study"],"phase":manifest["phase"],
            "planned":len(states),"statuses":dict(Counter(r["status"] for r in states)),
            "actual_recommendation_positions":actual if manifest["study"]=="study1" else None,
            "known_cost_estimates":known_costs}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command",choices=("audit","probe","estimate","mock","prepare","run","status"))
    cli.add_argument("--study",choices=("study1","study2"),default="study1")
    cli.add_argument("--phase",choices=protocol.PHASES,default="pilot")
    cli.add_argument("--env-file",type=Path)
    cli.add_argument("--materials",type=Path)
    cli.add_argument("--authorization",type=Path)
    cli.add_argument("--include-alternate-routes",action="store_true")
    args = cli.parse_args()
    try:
        dispatch(args)
    except (ValueError,OSError,KeyError) as exc:
        cli.exit(2,f"V4: {exc}\n")


def dispatch(args):
    spec = protocol.Spec()
    if args.command == "audit":
        show({"validated":spec.validate(),"source_sha256":spec.fingerprints()})
        return
    env = runtime.local_environment(args.env_file)
    routes = runtime.resolve_routes(env)
    if args.command == "probe":
        report = {"selected":runtime.probe(env,routes)}
        if args.include_alternate_routes:
            channel = "official" if routes["GPT"]["channel"] == "relay" else "relay"
            alternate = runtime.resolve_routes({**env,"V4_GPT_CHANNEL":channel})["GPT"]
            report["alternatives"] = runtime.probe(env,{"GPT":alternate})
        show(report)
        return
    if args.command == "estimate":
        phases = {f"{study}/{phase}":runtime.totals([j for j in jobs if j["phase"]==phase],routes)
                  for study,jobs in spec.rows.items() for phase in protocol.PHASES}
        show({"estimate_by_phase":phases,"routes":{k:runtime.public_route(v) for k,v in routes.items()}})
        return
    mode = "mock" if args.command=="mock" else "live"
    root = run_directory(spec,mode,args.study,args.phase)
    if args.command=="status":
        show(summarize(root,runner.read(root/"manifest.json")))
        return
    material = runner.read(args.materials) if args.materials else None
    if args.study=="study2" and mode=="mock" and material is None:
        material = mock_materials(spec,args.phase)
    if material is not None and args.study=="study1":
        raise ValueError("Study 1 uses no external materials")
    jobs = spec.plans(args.study,args.phase,material)
    if mode=="live" and material:
        all_ids = {c["content_id"] for j in jobs for c in j["candidates"]}
        for cid in all_ids:
            card = material["cards"][cid]
            if card["work_id"].startswith("fixture:") or ".invalid/" in card["source_url"]:
                raise ValueError("Mock work evidence cannot be sent")
    manifest = make_manifest(spec,args.study,args.phase,jobs,routes,mode,material)
    if mode=="mock":
        root = root/protocol.digest(manifest)[:12]
        runner.execute(root,manifest,mock_transport)
        show(summarize(root,manifest))
        return
    validate_shared_routes(root,manifest)
    if args.phase=="formal":
        check_formal(root,manifest)
    if args.command=="prepare":
        metadata = confirm_all_routes(env,routes)
        with runner.exclusive_run(root):
            runner.check_manifest(root/"manifest.json",manifest)
            draft = root/"authorization.template.json"
            if not draft.exists():
                runner.write_new(draft,{"approved":False,"manifest_sha256":protocol.digest(manifest),
                                        "max_requests":len(jobs),"ceiling":manifest["budget_estimate"],
                                        "accept_relay_price_and_identity_limits":False,
                                        "protocol_frozen_after_pilot":False})
            runner.write_new(root/"preflight"/(runner.now().translate(str.maketrans("", "", ":."))+".json"),metadata)
        show({"prepared":str(root),"manifest_sha256":protocol.digest(manifest),
              "request_count":len(jobs),"budget_estimate":manifest["budget_estimate"]})
        return
    if not args.authorization or not (root/"manifest.json").is_file():
        raise ValueError("Live run requires a previously prepared manifest and an explicit authorization file")
    if runner.read(root/"manifest.json") != manifest:
        raise ValueError("Live parameters, tasks, or materials differ from the prepared manifest")
    authorization = runner.read(args.authorization)
    runner.verify_authorization(manifest,authorization)
    confirm_all_routes(env,routes)
    secrets = [env[route["credential_env"]] for route in routes.values()]
    with httpx.Client(timeout=180,follow_redirects=False,transport=httpx.HTTPTransport(retries=0)) as http:
        def call(job):
            route = routes[job["model_family"]]
            return runtime.send(http,route,env[route["credential_env"]],job["request_body"],secrets)
        runner.execute(root,manifest,call,authorization["ceiling"])
    show(summarize(root,manifest))


if __name__=="__main__":
    main()
