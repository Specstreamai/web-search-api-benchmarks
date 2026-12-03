#!/usr/bin/env python3
"""Search API latency, schema parity and cost benchmark. Python 3.9+, standard library only.

Usage:
    python bench_latency.py queries.txt                 # every provider you hold a key for
    python bench_latency.py queries.txt --runs 3 --only specstream_fast,exa,tavily
    python bench_latency.py queries.txt --parity        # vendor call vs the same call on SpecStream's drop-in route

Keys come from environment variables; a provider without its key is skipped:
    SPECSTREAM_API_KEY, GOOGLE_CSE_KEY (+ GOOGLE_CSE_CX), EXA_API_KEY, TAVILY_API_KEY,
    FIRECRAWL_API_KEY, BRAVE_API_KEY, SERPAPI_KEY

Each call is written to out/latency.csv. The summary prints p50 and p95 latency, the error rate,
how many replies the provider's own result reader could parse (schema parity), and the cost per
1,000 calls at the published price of the exact call this script sends. Keys never reach the
output: URLs are redacted before they are printed or saved.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SPECSTREAM = "https://api.specstream.ai"
TIMEOUT = 60


@dataclass(frozen=True)
class Provider:
    """One search call: who sells it, what it costs, how to send it, how to read it."""

    name: str
    env: str
    price_per_1k: float  # USD per 1,000 calls of up to 10 results, for the call `build` sends
    price_source: str
    base: str  # the vendor's own base address
    dropin: str | None  # SpecStream's route that answers the same call, if any
    build: Callable[[str, str, str], tuple[str, str, dict, bytes | None]]
    parse: Callable[[dict], list[dict]]


def _get(url: str, params: dict, headers: dict | None = None):
    return "GET", f"{url}?{urllib.parse.urlencode(params)}", headers or {}, None


def _post(url: str, body: dict, headers: dict):
    return "POST", url, {**headers, "Content-Type": "application/json"}, json.dumps(body).encode()


def _rows(items, title="title", url="url", text="snippet") -> list[dict]:
    return [{"title": i.get(title) or "", "url": i.get(url) or "", "text": i.get(text) or ""}
            for i in items or [] if isinstance(i, dict)]


PROVIDERS: dict[str, Provider] = {
    "specstream_fast": Provider(
        "specstream_fast", "SPECSTREAM_API_KEY", 1.00, "https://specstream.ai/agents.md", SPECSTREAM, None,
        lambda base, key, q: _get(f"{base}/v1/web-search", {"q": q, "num": 10, "speed": "fast"},
                                  {"Authorization": f"Bearer {key}"}),
        lambda r: _rows((r.get("data") or {}).get("sources"))),
    "specstream": Provider(
        "specstream", "SPECSTREAM_API_KEY", 5.00, "https://specstream.ai/agents.md", SPECSTREAM, None,
        lambda base, key, q: _get(f"{base}/v1/web-search", {"q": q, "num": 10},
                                  {"Authorization": f"Bearer {key}"}),
        lambda r: _rows((r.get("data") or {}).get("sources"))),
    "google_cse": Provider(
        "google_cse", "GOOGLE_CSE_KEY", 5.00, "https://developers.google.com/custom-search/v1/overview",
        "https://www.googleapis.com", SPECSTREAM,
        lambda base, key, q: _get(f"{base}/customsearch/v1",
                                  {"key": key, "cx": os.environ.get("GOOGLE_CSE_CX", ""), "q": q, "num": 10}),
        lambda r: _rows(r.get("items"), url="link")),
    "exa": Provider(
        "exa", "EXA_API_KEY", 7.00, "https://exa.ai/pricing", "https://api.exa.ai", f"{SPECSTREAM}/exa",
        lambda base, key, q: _post(f"{base}/search", {"query": q, "numResults": 10}, {"x-api-key": key}),
        lambda r: _rows(r.get("results"), text="text")),
    "tavily": Provider(
        "tavily", "TAVILY_API_KEY", 8.00, "https://docs.tavily.com/documentation/api-credits",
        "https://api.tavily.com", f"{SPECSTREAM}/tavily",
        lambda base, key, q: _post(f"{base}/search", {"query": q, "max_results": 10, "search_depth": "basic"},
                                   {"Authorization": f"Bearer {key}"}),
        lambda r: _rows(r.get("results"), text="content")),
    "firecrawl": Provider(
        "firecrawl", "FIRECRAWL_API_KEY", 1.98, "https://www.firecrawl.dev/pricing",
        "https://api.firecrawl.dev", f"{SPECSTREAM}/firecrawl",
        lambda base, key, q: _post(f"{base}/v2/search", {"query": q, "limit": 10},
                                   {"Authorization": f"Bearer {key}"}),
        lambda r: _rows((r.get("data") or {}).get("web"), text="description")),
    "brave": Provider(
        "brave", "BRAVE_API_KEY", 5.00, "https://brave.com/search/api/",
        "https://api.search.brave.com", SPECSTREAM,
        lambda base, key, q: _get(f"{base}/res/v1/web/search", {"q": q, "count": 10},
                                  {"X-Subscription-Token": key, "Accept": "application/json"}),
        lambda r: _rows((r.get("web") or {}).get("results"), text="description")),
    "serpapi": Provider(
        "serpapi", "SERPAPI_KEY", 25.00, "https://serpapi.com/pricing", "https://serpapi.com",
        f"{SPECSTREAM}/serpapi",
        lambda base, key, q: _get(f"{base}/search.json", {"engine": "google", "q": q, "api_key": key}),
        lambda r: _rows(r.get("organic_results"), url="link")),
}

# Every drop-in route runs SpecStream's fast tier unless it asks for the default search.
DROPIN_PRICE_PER_1K = 1.00

_SECRET = re.compile(r"(?i)((?:api_?key|key|token)=)[^&\s]+")


def redact(text: str) -> str:
    """Hide keys that ride in a query string (Google CSE, SerpApi)."""
    return _SECRET.sub(r"\1***", text)


def call(method: str, url: str, headers: dict, body: bytes | None) -> tuple[int, float, dict | None]:
    """One HTTP call. Returns (status, milliseconds, parsed JSON or None)."""
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"User-Agent": "search-api-bench/1.0", **headers})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as err:
        status, raw = err.code, err.read() or b""
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, (time.perf_counter() - start) * 1000, None
    ms = (time.perf_counter() - start) * 1000
    try:
        return status, ms, json.loads(raw or b"null")
    except ValueError:
        return status, ms, None


def percentile(values: list[float], pct: float) -> float:
    """Nearest rank percentile; 0.0 on an empty list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def key_paths(obj, prefix: str = "") -> set[str]:
    """Every key path in a JSON reply, with list items folded to []."""
    paths: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else k
            paths.add(p)
            paths |= key_paths(v, p)
    elif isinstance(obj, list):
        for v in obj[:3]:
            paths |= key_paths(v, f"{prefix}[]")
    return paths


def run_one(label: str, prov: Provider, base: str, key: str, query: str) -> dict:
    method, url, headers, body = prov.build(base, key, query)
    status, ms, reply = call(method, url, headers, body)
    rows = prov.parse(reply) if isinstance(reply, dict) and 200 <= status < 300 else []
    parsed = sum(1 for r in rows if r["title"] and r["url"])
    return {"provider": label, "url": redact(url), "status": status, "ms": round(ms, 1),
            "results": len(rows), "parsed": parsed, "reply": reply}


def summarize(records: list[dict], prices: dict[str, float]) -> list[dict]:
    out = []
    for label in dict.fromkeys(r["provider"] for r in records):
        rs = [r for r in records if r["provider"] == label]
        ok = [r for r in rs if 200 <= r["status"] < 300]
        lat = [r["ms"] for r in ok]
        out.append({
            "provider": label, "calls": len(rs), "ok": len(ok),
            "error_rate": round(1 - len(ok) / len(rs), 3) if rs else 0.0,
            "p50_ms": round(percentile(lat, 50)), "p95_ms": round(percentile(lat, 95)),
            "mean_results": round(statistics.mean([r["results"] for r in ok]), 1) if ok else 0.0,
            "schema_parity": round(sum(1 for r in ok if r["parsed"]) / len(ok), 3) if ok else 0.0,
            "usd_per_1k": prices.get(label, 0.0),
            "usd_this_run": round(prices.get(label, 0.0) * len(ok) / 1000, 4),  # successful calls only
        })
    return out


def print_table(rows: list[dict]) -> None:
    cols = ["provider", "calls", "ok", "error_rate", "p50_ms", "p95_ms", "mean_results",
            "schema_parity", "usd_per_1k", "usd_this_run"]
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols} if rows else {}
    print("  ".join(c.ljust(widths[c]) for c in cols))
    for r in rows:
        print("  ".join(str(r[c]).ljust(widths[c]) for c in cols))


def load_queries(path: str) -> list[str]:
    return [q.strip() for q in Path(path).read_text(encoding="utf-8").splitlines()
            if q.strip() and not q.lstrip().startswith("#")]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("queries", help="text file, one query per line")
    ap.add_argument("--runs", type=int, default=1, help="rounds over the query file")
    ap.add_argument("--only", default="", help="comma separated provider names")
    ap.add_argument("--parity", action="store_true",
                    help="send each vendor's own call to its SpecStream drop-in route as well")
    ap.add_argument("--out", default="out", help="folder for latency.csv and summary.json")
    ap.add_argument("--pause", type=float, default=0.2, help="seconds between calls")
    args = ap.parse_args(argv)

    queries = load_queries(args.queries)
    wanted = [p for p in args.only.split(",") if p] or list(PROVIDERS)
    ss_key = os.environ.get("SPECSTREAM_API_KEY", "")
    plan: list[tuple[str, Provider, str, str]] = []
    prices: dict[str, float] = {}
    for name in wanted:
        prov = PROVIDERS[name]
        key = os.environ.get(prov.env, "")
        if key:
            plan.append((name, prov, prov.base, key))
            prices[name] = prov.price_per_1k
        if args.parity and prov.dropin and ss_key:
            label = f"{name}@specstream"
            plan.append((label, prov, prov.dropin, ss_key))
            prices[label] = DROPIN_PRICE_PER_1K
    if not plan:
        print("No provider key set. Export SPECSTREAM_API_KEY or another provider's key.", file=sys.stderr)
        return 2

    records: list[dict] = []
    for _ in range(args.runs):
        for q in queries:
            for label, prov, base, key in plan:
                records.append(run_one(label, prov, base, key, q))
                time.sleep(args.pause)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "latency.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["provider", "url", "status", "ms", "results", "parsed"])
        w.writeheader()
        for r in records:
            w.writerow({k: r[k] for k in w.fieldnames})
    summary = summarize(records, prices)
    report: dict = {"summary": summary}
    if args.parity:
        report["parity"] = parity_report(records)
    (out / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print_table(summary)
    for name, diff in report.get("parity", {}).items():
        print(f"\n{name}: vendor keys missing on SpecStream: {diff['missing_on_specstream'] or 'none'}")
    return 0


def parity_report(records: list[dict]) -> dict:
    """For each vendor run beside its drop-in, list the reply key paths one side lacks."""
    out = {}
    for label in {r["provider"] for r in records if r["provider"].endswith("@specstream")}:
        vendor = label.split("@")[0]
        v = set().union(*[key_paths(r["reply"]) for r in records if r["provider"] == vendor and r["reply"]] or [set()])
        s = set().union(*[key_paths(r["reply"]) for r in records if r["provider"] == label and r["reply"]] or [set()])
        if v and s:
            out[vendor] = {"missing_on_specstream": sorted(v - s), "extra_on_specstream": sorted(s - v)}
    return out


if __name__ == "__main__":
    sys.exit(main())
