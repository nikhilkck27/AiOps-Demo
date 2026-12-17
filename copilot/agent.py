import json, subprocess, urllib.request
import gateway   # at the top with your other imports
from retrieve import retrieve
import time, datetime

CHAT_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"

ALERT = {
    "alertname": "PodinfoHighLatency",
    "namespace": "demo",
    "summary": "podinfo p99 latency above threshold",
    "value": 4.9615,
}

ALERT = {
    "alertname": "PodinfoCrashLooping",
    "namespace": "demo",
    "summary": "podinfo container restarted more than twice in 10 minutes",
    "value": 3,
}

# --- Tools the agent may call (read-only) ---

def chat_full(messages):
    return gateway.call("cheap", messages, team="oncall", tools=TOOLS)

def kubectl_get_resources(deployment, namespace):
    out = subprocess.run(
        ["kubectl", "get", "deploy", deployment, "-n", namespace,
         "-o", "jsonpath={.spec.template.spec.containers[0].resources}"],
        capture_output=True, text=True, timeout=10,
    )
    if out.returncode != 0:
        return f"Error running kubectl: {out.stderr.strip()}"

    try:
        res = json.loads(out.stdout or "{}")
    except json.JSONDecodeError:
        return f"Could not parse resources: {out.stdout!r}"

    requests = res.get("requests", {})
    limits = res.get("limits", {})
    cpu_limit = limits.get("cpu")
    mem_limit = limits.get("memory")

    lines = [
        f"Deployment {deployment} in namespace {namespace}:",
        f"- CPU request: {requests.get('cpu', 'none')}; CPU limit: {cpu_limit or 'NONE'}",
        f"- Memory request: {requests.get('memory', 'none')}; Memory limit: {mem_limit or 'NONE'}",
    ]
    if cpu_limit is None:
        lines.append("- No CPU limit is set, so CPU throttling is impossible. Rule out CPU throttling as a cause.")
    if mem_limit is None:
        lines.append("- No memory limit is set, so an OOMKill from the container limit is impossible.")
    return "\n".join(lines)

def kubectl_rollout_restart(deployment, namespace):
    out = subprocess.run(
        ["kubectl", "rollout", "restart", "deploy", deployment, "-n", namespace],
        capture_output=True, text=True, timeout=10,
    )
    return out.stdout or out.stderr

def run_eval(alert):
    hits = retrieve(alert["summary"], k=1)
    runbook = open(hits[0]["file"]).read()
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps(alert) + "\n\nRunbook:\n" + runbook},
    ]
    for step in range(5):
        resp = chat_full(messages)
        msg = resp["message"]
        messages.append(msg)
        calls = msg.get("tool_calls")
        if not calls:
            return msg["content"]
        for call in calls:
            name = call["function"]["name"]
            if name in NEEDS_APPROVAL:
                result = "DENIED (eval mode: no writes)."     # auto-deny, no human prompt
            else:
                result = TOOL_FNS[name](**call["function"]["arguments"])
            messages.append({"role": "tool", "content": result})
    return None

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "kubectl_get_resources",
            "description": "Get the CPU/memory requests and limits set on a deployment's container.",
            "parameters": {
                "type": "object",
                "properties": {
                    "deployment": {"type": "string"},
                    "namespace": {"type": "string"},
                },
                "required": ["deployment", "namespace"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "kubectl_rollout_restart",
            "description": "Restart a deployment by rolling its pods. This changes cluster state.",
            "parameters": {
                "type": "object",
                "properties": {
                    "deployment": {"type": "string"},
                    "namespace": {"type": "string"},
                },
                "required": ["deployment", "namespace"],
            },
        },
    },
]
TOOL_FNS = {
    "kubectl_get_resources": kubectl_get_resources,
    "kubectl_rollout_restart": kubectl_rollout_restart,
}

NEEDS_APPROVAL = {"kubectl_rollout_restart"}

SYSTEM = (
    "You are an on-call assistant investigating an alert. "
    "You have read-only tools. Before naming a likely cause, call tools to check live state. "
    "For a latency alert, check whether the container has a CPU limit before blaming CPU throttling. "
    "When you have enough information, give a final answer as plain text: likely_cause and first_check."
    "If the resources output has no limits.cpu field, CPU throttling is impossible — rule it out and check another cause."
    "If the alert is a crash loop and you have identified the cause, "
    "you may call kubectl_rollout_restart to recover the service."    
)

def chat(messages):
    body = {"model": MODEL, "stream": False, "messages": messages,
            "tools": TOOLS, "options": {"temperature": 0.0}}
    req = urllib.request.Request(CHAT_URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))["message"]

def run(alert=ALERT):
    start = time.time()
    hits = retrieve(alert["summary"], k=1)
    runbook_file = hits[0]["file"]
    runbook = open(runbook_file).read()
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps(alert) + "\n\nRunbook:\n" + runbook},
    ]

    tools_called = []
    tokens_in = tokens_out = 0
    final = None

    for step in range(5):
        resp = chat_full(messages)          # see edit 3: returns the whole response
        msg = resp["message"]
        messages.append(msg)
        tokens_in += resp.get("prompt_eval_count", 0)
        tokens_out += resp.get("eval_count", 0)

        calls = msg.get("tool_calls")
        if not calls:
            final = msg["content"]
            break
        for call in calls:
            name = call["function"]["name"]
            args = call["function"]["arguments"]
            tools_called.append(name)
            print(f"[agent calls] {name}({args})")
            if name in NEEDS_APPROVAL:
                print(f"\n[APPROVAL REQUIRED] The agent wants to run: {name}({args})")
                if input("Allow this? (yes/no): ").strip().lower() == "yes":
                    result = TOOL_FNS[name](**args)
                else:
                    result = "DENIED by human operator. Do not retry. Suggest this action to the human instead."
            else:
                result = TOOL_FNS[name](**args)
            print(f"[tool result] {result}")
            messages.append({"role": "tool", "content": result})

    record = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "alert": alert["alertname"],
        "runbook": runbook_file,
        "retrieval_score": round(hits[0]["score"], 3),
        "tools_called": tools_called,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_s": round(time.time() - start, 2),
        "final_answer": final,
    }
    with open("copilot/runs.jsonl", "a") as f:
        f.write(json.dumps(record) + "\n")

    print("FINAL ANSWER:\n", final)
    print("TRACE:", json.dumps(record))
    print("GATEWAY USAGE:", json.dumps(gateway.usage_report()))

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--test-gate":
        # Simulate the model requesting the dangerous tool
        name, args = "kubectl_rollout_restart", {"deployment": "podinfo", "namespace": "demo"}
        print(f"[agent calls] {name}({args})")
        if name in NEEDS_APPROVAL:
            print(f"\n[APPROVAL REQUIRED] The agent wants to run: {name}({args})")
            if input("Allow this? (yes/no): ").strip().lower() == "yes":
                print("[tool result]", TOOL_FNS[name](**args))
            else:
                print("[tool result] DENIED by human operator.")
    else:
        run()