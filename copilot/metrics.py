import json, statistics

rows = [json.loads(line) for line in open("copilot/runs.jsonl")]

print(f"total runs: {len(rows)}")
print(f"avg tokens in:  {statistics.mean(r['tokens_in'] for r in rows):.0f}")
print(f"avg tokens out: {statistics.mean(r['tokens_out'] for r in rows):.0f}")
print(f"avg latency:    {statistics.mean(r['latency_s'] for r in rows):.1f}s")

# cost estimate: pick any public price to make it concrete, e.g. $0.15 / 1M input, $0.60 / 1M output
cost = sum(r["tokens_in"] * 0.15 + r["tokens_out"] * 0.60 for r in rows) / 1_000_000
print(f"est. cost if run on a hosted model: ${cost:.4f}")

from collections import Counter
tools = Counter(t for r in rows for t in r["tools_called"])
print("tool calls:", dict(tools))