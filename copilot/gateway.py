import json, hashlib, urllib.request
from collections import defaultdict

CHAT_URL = "http://localhost:11434/api/chat"

# 1. Routing: a logical name -> an actual model. Swap models here, not in app code.
ROUTES = {
    "cheap": "llama3.2:3b",
    "smart": "qwen2.5:7b",
}

# 2. Cache: exact-match on (model, messages)
_cache = {}

# 3. Per-team token accounting + a simple quota
_usage = defaultdict(lambda: {"calls": 0, "tokens_in": 0, "tokens_out": 0, "cache_hits": 0})
QUOTA_TOKENS = 100_000   # per team, for the demo

def _key(model, messages):
    blob = json.dumps({"model": model, "messages": messages}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()

def call(route, messages, team="default", tools=None, temperature=0.0):
    model = ROUTES.get(route, route)        # accept a logical name or a raw model

    u = _usage[team]
    if u["tokens_in"] + u["tokens_out"] >= QUOTA_TOKENS:
        raise RuntimeError(f"Quota exceeded for team '{team}'")

    key = _key(model, messages)
    if key in _cache:
        u["cache_hits"] += 1
        return _cache[key]                  # no model call, no new tokens

    body = {"model": model, "stream": False, "messages": messages,
            "options": {"temperature": temperature}}
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(CHAT_URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    resp = json.load(urllib.request.urlopen(req))

    u["calls"] += 1
    u["tokens_in"] += resp.get("prompt_eval_count", 0)
    u["tokens_out"] += resp.get("eval_count", 0)
    _cache[key] = resp
    return resp

def usage_report():
    return dict(_usage)