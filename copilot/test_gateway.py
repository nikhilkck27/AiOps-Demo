from gateway import call, usage_report

msgs = [{"role": "user", "content": "In one word, what is Kubernetes?"}]

r1 = call("cheap", msgs, team="sre")           # real model call
r2 = call("cheap", msgs, team="sre")           # identical -> cache hit
print("answer:", r1["message"]["content"])
print("usage:", usage_report())