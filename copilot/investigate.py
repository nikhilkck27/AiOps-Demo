import json, urllib.request
from retrieve import retrieve   # reuse your retrieval function

CHAT_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"

ALERT = {
    "alertname": "PodinfoHighLatency",
    "severity": "page",
    "namespace": "demo",
    "summary": "podinfo p99 latency above threshold",
    "value": 4.9615,
    "active_since": "2m13s",
}

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "likely_cause": {"type": "string"},
        "first_check": {"type": "string"},
        "severity": {"type": "string", "enum": ["low", "medium", "high"]},
    },
    "required": ["summary", "likely_cause", "first_check", "severity"],
}

SYSTEM = (
    "You are an on-call assistant. Given an alert and a runbook, reply with JSON only, "
    "using the schema provided. Base likely_cause and first_check on the runbook. "
    'If the runbook does not cover it, set the field to "unknown".'
    "first_check must be an exact command or PromQL query copied from the runbook's Confirm section. "
    "likely_cause must be one of the causes listed in the runbook, or \"unknown\" only if none fit."
)

def investigate(alert, temperature=0.0):
    # 1. Retrieve the single best runbook for this alert
    hits = retrieve(alert["summary"], k=1)
    runbook_text = open(hits[0]["file"]).read()

    # 2. Build the request
    user_msg = json.dumps(alert) + "\n\nRunbook:\n" + runbook_text
    body = {
        "model": MODEL,
        "stream": False,
        "format": SCHEMA,
        "options": {"temperature": temperature},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_msg},
        ],
    }

    # 3. Call the model and parse the JSON answer
    req = urllib.request.Request(
        CHAT_URL, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    resp = json.load(urllib.request.urlopen(req))
    answer = json.loads(resp["message"]["content"])

    return {
        "retrieved_runbook": hits[0]["file"],
        "retrieval_score": round(hits[0]["score"], 3),
        "answer": answer,
        "tokens": {"in": resp["prompt_eval_count"], "out": resp["eval_count"]},
    }

if __name__ == "__main__":
    print(json.dumps(investigate(ALERT), indent=2))