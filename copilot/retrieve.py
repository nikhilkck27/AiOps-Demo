import glob, json, math, sys, urllib.request

EMBED_URL = "http://localhost:11434/api/embed"
EMBED_MODEL = "nomic-embed-text"

def embed(texts):
    body = {"model": EMBED_MODEL, "input": texts}
    req = urllib.request.Request(EMBED_URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))["embeddings"]

def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))

# Chunk each runbook into sections at "## " headings, embed once
chunks = []
for path in sorted(glob.glob("docs/runbooks/*.md")):
    text = open(path).read()
    title = text.splitlines()[0]
    for section in text.split("\n## ")[1:]:
        chunks.append({"file": path, "heading": section.splitlines()[0], "text": f"{title}\n## {section}"})
vectors = embed(["search_document: " + c["text"] for c in chunks])

def retrieve(query, k=3):
    qvec = embed(["search_query: " + query])[0]
    scored = [(cosine(qvec, v), c) for c, v in zip(chunks, vectors)]
    scored.sort(key=lambda sc: sc[0], reverse=True)
    return [dict(c, score=s) for s, c in scored[:k]]

# Your evaluation set: (query, runbook file that should rank first)
EVAL = [
    # alert-style wording
    ("podinfo p99 latency above threshold", "docs/runbooks/high-latency.md"),
    ("podinfo container restarted more than twice in 10 minutes", "docs/runbooks/crash-loop.md"),
    ("5xx ratio above threshold", "docs/runbooks/error-rate.md"),
    # vague, human-style
    ("pods keep dying", "docs/runbooks/crash-loop.md"),
    ("users are complaining the app is slow", "docs/runbooks/high-latency.md"),
    ("the service is throwing errors", "docs/runbooks/error-rate.md"),
    ("everything times out under load", "docs/runbooks/high-latency.md"),
    # tricky / overlapping
    ("some pods are returning 502 errors", "docs/runbooks/error-rate.md"),
    ("a database query locked the request and it hangs", "docs/runbooks/high-latency.md"),
    ("requests are failing and the page is slow", "docs/runbooks/error-rate.md"),  # genuinely ambiguous
]

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--eval":
        top1 = top3 = 0
        for q, expected in EVAL:
            hits = retrieve(q, 3)
            t1 = hits[0]["file"] == expected
            t3 = expected in [h["file"] for h in hits]
            top1 += t1
            top3 += t3
            print(f'{"OK  " if t1 else "MISS"}  {q!r} -> {hits[0]["file"]} ({hits[0]["score"]:.3f})')
        print(f"\ntop-1: {top1}/{len(EVAL)}, top-3: {top3}/{len(EVAL)}")
    else:
        for h in retrieve(sys.argv[1], 3):
            print(f'{h["score"]:.3f}  {h["file"]}  ## {h["heading"]}')