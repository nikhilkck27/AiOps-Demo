import json, sys, urllib.request

URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"
TEMPERATURE = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
runbook = open("./docs/runbooks/high-latency.md").read()   # adjust the path to where you run it

# A real alert from your lab (PodinfoHighLatency, firing)
ALERT = {
    "alertname": "PodinfoHighLatency",
    "severity": "page",
    "namespace": "demo",
    "summary": "podinfo p99 latency above threshold",
    "expr": "histogram_quantile(0.99, ...) > 1",
    "for": "2m",
    "value": 4.9615,
    "active_since": "2m13s",
}

SYSTEM = (
    "You are an on-call assistant. Given an alert and a runbook, reply with JSON only, "
    'with keys: "summary" (one sentence), "likely_cause" (one sentence), '
    '"first_check" (one query or command from the runbook), "severity" (low, medium or high). '
    "Use only the alert and the runbook. If something is unknown, say \"unknown\"."
)

body = {
    "model": MODEL,
    "stream": False,
    "format": "json",
    "options": {"temperature": TEMPERATURE},
    "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps(ALERT)},
        {"role": "user", "content": json.dumps(ALERT) + "\n\nRunbook:\n" + runbook},
    ],
}

req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
resp = json.load(urllib.request.urlopen(req))

print(resp["message"]["content"])
print(f'\ntokens in: {resp["prompt_eval_count"]}, out: {resp["eval_count"]}, '
      f'time: {resp["total_duration"]/1e9:.1f}s')