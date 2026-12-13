"""Metadata-only route probes plus single-request text transport."""
import json
import os
import re
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

import httpx

from .protocol import text_hash

TEMPLATE = Path(__file__).with_name("config") / "model_routes.template.json"
QWEN_WORKSPACE = re.compile(r"[a-z0-9-]+\.cn-beijing\.maas\.aliyuncs\.com")


def load_template(env=None):
    env = env or {}
    cfg = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    routes = {}
    for family, default in cfg["defaults"].items():
        channel = env.get(f"V4_{family.upper()}_CHANNEL") or default
        if channel not in cfg["options"][family]:
            raise ValueError(f"Unsupported channel for {family}")
        routes[family] = {**cfg["options"][family][channel], "family":family, "channel":channel,
                          "timeout_seconds":cfg["timeout_seconds"],
                          "max_output_tokens":cfg["max_output_tokens"],
                          "planning_input_tokens":cfg["planning_input_tokens_per_request"]}
    return routes


def local_environment(path):
    if path:
        from dotenv import dotenv_values
        if not path.is_file():
            raise ValueError("Local environment file missing")
        return {**dotenv_values(path, interpolate=False), **os.environ}
    return dict(os.environ)


def resolve_routes(env):
    routes = load_template(env)
    qwen = routes["Qwen"]
    base = (env.get(qwen["base_url_env"]) or "").rstrip("/")
    if base:
        u = urlsplit(base)
        if (u.scheme != "https" or not QWEN_WORKSPACE.fullmatch(u.hostname or "")
                or u.username or u.password or u.port not in (None,443) or
                u.path != "/compatible-mode/v1" or u.query or u.fragment):
            raise ValueError("Qwen endpoint is not the configured official Beijing workspace form")
    qwen["base_url"] = base
    return routes


def public_route(route):
    return {**{k:v for k,v in route.items() if k != "base_url"},
            "endpoint_host_class":"Beijing workspace (private hostname)" if route["family"] == "Qwen"
            else urlsplit(route.get("base_url","")).hostname,
            "endpoint_sha256":text_hash(route["base_url"]) if route.get("base_url") else None,
            "upstream_identity_independently_verified":False if route["channel"] == "relay" else None}


def body(route, prompt):
    settings = {route["output_field"]:route["max_output_tokens"], **route["parameters"]}
    if route["surface"] == "gemini":
        return {"contents":[{"role":"user","parts":[{"text":prompt}]}], "generationConfig":settings}
    return {"model":route["model"], "messages":[{"role":"user","content":prompt}], **settings}


def headers(route, secret):
    name, value = ("x-goog-api-key", secret) if route["surface"] == "gemini" else (
        "Authorization", f"Bearer {secret}")
    return {name:value}


def json_object(response):
    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data,dict) else {}


def check_catalog(route, env, client):
    secret = env.get(route["credential_env"])
    result = {"family":route["family"], "model":route["model"], "channel":route["channel"],
              "credential_present":bool(secret), "exact_id_confirmed":False, "generation_verified":False,
              "checked_at_utc":datetime.now(timezone.utc).isoformat(), "metadata_requests":[]}
    if not secret or not route.get("base_url"):
        return {**result,"status":"missing_credential_or_endpoint"}

    def get(suffix):
        response = client.get(route["base_url"]+suffix, headers=headers(route,secret))
        data = json_object(response)
        result["metadata_requests"].append({"path":suffix,"http_status":response.status_code,
                                            "application_error":"error" in data})
        return data if response.is_success and "error" not in data else {}

    try:
        model = route["model"]
        if route["surface"] == "gemini" or route["channel"] == "relay":
            detail = get("/models/" + model)
            confirmed = detail.get("id") == model or detail.get("name") == f"models/{model}"
            if route["surface"] == "gemini":
                methods = detail.get("supportedGenerationMethods")
                result["advertised_generation_methods"] = methods
                if isinstance(methods,list) and "generateContent" not in methods:
                    confirmed = False
        else:
            listing = get("/models")
            confirmed = any(isinstance(row,dict) and row.get("id") == model
                            for row in (listing.get("data") or []))
        return {**result,"exact_id_confirmed":confirmed,
                "status":"catalog_confirmed" if confirmed else "exact_model_not_confirmed"}
    except httpx.HTTPError as exc:
        return {**result,"status":"catalog_unreachable","error_class":type(exc).__name__}


def probe(env, options=None):
    routes = options or resolve_routes(env)
    with httpx.Client(timeout=10, follow_redirects=False) as client:
        return {family:check_catalog(route,env,client) for family,route in routes.items()}


def price_for_usage(route, input_tokens, output_tokens):
    if (type(input_tokens) is not int or type(output_tokens) is not int
            or min(input_tokens,output_tokens) < 0):
        return None
    price = route["price"]
    return {"currency":price["currency"],
            "estimate":str((input_tokens * Decimal(price["input"]) +
                            output_tokens * Decimal(price["output"]))/1000000)}


def totals(jobs,routes):
    values = {}
    for job in jobs:
        route = routes[job["model_family"]]
        cost = price_for_usage(route,route["planning_input_tokens"],route["max_output_tokens"])
        currency = cost["currency"]
        values[currency] = values.get(currency,Decimal(0)) + Decimal(cost["estimate"])
    return {key:str(value.quantize(Decimal("0.000001"),rounding=ROUND_CEILING))
            for key,value in sorted(values.items())}


def verify_pricing(routes):
    today = date.today().isoformat()
    if any(r["price"].get("valid_through",today) < today for r in routes.values()):
        raise ValueError("A price estimate has expired; refresh the route template before authorization")


def normalize_response(data, route):
    if route["surface"] == "gemini":
        candidate = (data.get("candidates") or [{}])[0]
        blocks = (candidate.get("content") or {}).get("parts") or []
        text = "".join(p.get("text","") for p in blocks
                       if isinstance(p,dict) and not p.get("thought") and isinstance(p.get("text"),str))
        usage = data.get("usageMetadata") or {}
        i = usage.get("promptTokenCount")
        o = usage.get("candidatesTokenCount")
        thinking = usage.get("thoughtsTokenCount",0)
        if type(o) is int and type(thinking) is int:
            o += thinking
        reason = candidate.get("finishReason") or (data.get("promptFeedback") or {}).get("blockReason")
        refusal = reason in {"SAFETY","BLOCKLIST","PROHIBITED_CONTENT","SPII","RECITATION","OTHER"}
        model, response_id = data.get("modelVersion"), data.get("responseId")
    else:
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        text = message.get("content")
        usage = data.get("usage") or {}
        i, o = usage.get("prompt_tokens"), usage.get("completion_tokens")
        reason = choice.get("finish_reason")
        refusal = bool(message.get("refusal")) or reason == "content_filter"
        model, response_id = data.get("model"), data.get("id")
    return {"text":text if isinstance(text,str) else "", "provider_refusal":refusal,
            "finish_reason":reason, "returned_model_id":model, "response_id":response_id,
            "usage":usage or None, "cost_estimate":price_for_usage(route,i,o)}


def send(client, route, secret, request, known_secrets=()):
    """A single POST. No redirects, tool declarations or automatic retries."""
    suffix = f"/models/{route['model']}:generateContent" if route["surface"] == "gemini" else "/chat/completions"
    start = monotonic()
    reply = client.post(route["base_url"]+suffix, headers=headers(route,secret), json=request)
    elapsed = monotonic()-start
    response_body = reply.text
    for value in {secret,*known_secrets}:
        if value and len(value) >= 8:
            response_body = response_body.replace(value,"[REDACTED_CREDENTIAL]")
    try:
        original = json.loads(response_body)
        data = original if isinstance(original,dict) else {}
    except ValueError:
        data = {}
    try:
        normalized = normalize_response(data,route)
    except (TypeError,AttributeError,KeyError,IndexError):
        normalized = {"text":"","usage":None,"invalid_envelope":True}
    provider_id = reply.headers.get("x-request-id") or reply.headers.get("x-goog-request-id")
    if any(value and len(value)>=8 and value in (provider_id or "") for value in {secret,*known_secrets}):
        provider_id = "[REDACTED_CREDENTIAL]"
    return {**normalized,"request":request,"response_body":response_body,
            "http_status":reply.status_code,"latency_seconds":elapsed,"provider_error":"error" in data,
            "provider_request_id":provider_id}
