# bench.py: python bench.py  (set the API keys you have as env vars)
import os
import statistics
import time
import requests

QUERIES = [
    "eu ai act enforcement date",
    "postgres 17 release notes logical replication",
    "best practices rate limiting api gateway",
    "who acquired tavily",
    "python requests retry backoff example",
]

def specstream(q):
    return requests.get(
        "https://api.specstream.ai/v1/web-search",
        headers={"Authorization": f"Bearer {os.environ['SPECSTREAM_API_KEY']}"},
        params={"q": q, "num": 10, "speed": "fast"}, timeout=60)

def exa(q):
    return requests.post(
        "https://api.exa.ai/search",
        headers={"x-api-key": os.environ["EXA_API_KEY"]},
        json={"query": q, "numResults": 10}, timeout=60)

def tavily(q):
    return requests.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {os.environ['TAVILY_API_KEY']}"},
        json={"query": q, "max_results": 10}, timeout=60)

def brave(q):
    return requests.get(
        "https://api.search.brave.com/res/v1/web/search",
        headers={"X-Subscription-Token": os.environ["BRAVE_API_KEY"]},
        params={"q": q, "count": 10}, timeout=60)

def serper(q):
    return requests.post(
        "https://google.serper.dev/search",
        headers={"X-API-KEY": os.environ["SERPER_API_KEY"]},
        json={"q": q, "num": 10}, timeout=60)

PROVIDERS = {
    "specstream": ("SPECSTREAM_API_KEY", specstream),
    "exa": ("EXA_API_KEY", exa),
    "tavily": ("TAVILY_API_KEY", tavily),
    "brave": ("BRAVE_API_KEY", brave),
    "serper": ("SERPER_API_KEY", serper),
}

ROUNDS = 4
for name, (env, call) in PROVIDERS.items():
    if not os.environ.get(env):
        print(f"{name:11} skipped ({env} not set)")
        continue
    times, errors = [], 0
    for _ in range(ROUNDS):
        for q in QUERIES:
            t0 = time.perf_counter()
            try:
                r = call(q)
                r.raise_for_status()
                times.append((time.perf_counter() - t0) * 1000)
            except requests.RequestException:
                errors += 1
    if times:
        times.sort()
        p90 = times[int(0.9 * (len(times) - 1))]
        print(f"{name:11} n={len(times):3} median={statistics.median(times):7.0f} ms  p90={p90:7.0f} ms  errors={errors}")
    else:
        print(f"{name:11} all {errors} calls failed")
