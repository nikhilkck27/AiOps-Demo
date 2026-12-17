import json
from agent import run_eval   # see note below

# (alert dict, expected cause keyword)
CASES = [
    ({"alertname": "PodinfoHighLatency", "namespace": "demo",
      "summary": "podinfo p99 latency above threshold", "value": 4.9},
      "pool"),   # expected: agent should RULE OUT throttling, so this tests the hard case
    ({"alertname": "PodinfoCrashLooping", "namespace": "demo",
      "summary": "podinfo container restarted more than twice in 10 minutes", "value": 3},
     "probe"),
]

passed = 0
for alert, expected in CASES:
    answer = run_eval(alert)            # runs the agent, returns final answer text
    ok = expected.lower() in (answer or "").lower()
    passed += ok
    print(f'{"PASS" if ok else "FAIL"}  expected "{expected}"')
    print(f'   got: {answer!r}\n')

print(f"keyword accuracy: {passed}/{len(CASES)}")
print("NOTE: keyword match can't see negation or synonyms — read the answers above by hand.")