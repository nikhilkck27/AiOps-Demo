import json, subprocess, urllib.request
from retrieve import retrieve

CHAT_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"

ALERT = {
    "alertname": "PodinfoHighLatency",
    "namespace": "demo",
    "summary": "podinfo p99 latency above threshold",
    "value": 4.9615,
}

# --- Tools the agent may call (read-only) ---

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


TOOLS = [{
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
}]
TOOL_FNS = {"kubectl_get_resources": kubectl_get_resources}

SYSTEM = (
    "You are an on-call assistant investigating an alert. "
    "You have read-only tools. Before naming a likely cause, call tools to check live state. "
    "For a latency alert, check whether the container has a CPU limit before blaming CPU throttling. "
    "When you have enough information, give a final answer as plain text: likely_cause and first_check."
    "If the resources output has no limits.cpu field, CPU throttling is impossible — rule it out and check another cause."
)

def chat(messages):
    body = {"model": MODEL, "stream": False, "messages": messages,
            "tools": TOOLS, "options": {"temperature": 0.0}}
    req = urllib.request.Request(CHAT_URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))["message"]

def run():
    hits = retrieve(ALERT["summary"], k=1)
    runbook = open(hits[0]["file"]).read()
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps(ALERT) + "\n\nRunbook:\n" + runbook},
    ]

    for step in range(5):                     # cap the loop so it can't run forever
        msg = chat(messages)
        messages.append(msg)
        calls = msg.get("tool_calls")
        if not calls:
            print("FINAL ANSWER:\n", msg["content"])
            return
        for call in calls:
            name = call["function"]["name"]
            args = call["function"]["arguments"]
            print(f"[agent calls] {name}({args})")
            result = TOOL_FNS[name](**args)   # all read-only, so run freely
            print(f"[tool result] {result}")
            messages.append({"role": "tool", "content": result})
    print("Stopped: hit step limit.")

if __name__ == "__main__":
    run()