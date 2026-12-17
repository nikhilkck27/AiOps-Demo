import agent

agent.run()   # first run — populates the cache
print("\n--- second run (same alert) ---\n")
agent.run()   # second run — first model call should be a cache hit