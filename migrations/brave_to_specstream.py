"""Brave Search API to SpecStream.

SpecStream answers Brave's GET /res/v1/web/search in Brave's reply shape (web.results[].title, url, description).

The one line that changes:
    BASE = "https://api.search.brave.com"       # before
    BASE = "https://api.specstream.ai"          # after, with your SpecStream key in X-Subscription-Token

Run:  SPECSTREAM_API_KEY=... python migrations/brave_to_specstream.py "your query"
"""
import json
import os
import sys
import urllib.parse
import urllib.request

BASE = os.environ.get("BRAVE_BASE_URL", "https://api.specstream.ai")  # was https://api.search.brave.com


def search(query, count=10):
    req = urllib.request.Request(
        f"{BASE}/res/v1/web/search?{urllib.parse.urlencode({'q': query, 'count': count})}",
        headers={"X-Subscription-Token": os.environ["SPECSTREAM_API_KEY"], "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        reply = json.load(resp)
    results = (reply.get("web") or {}).get("results", [])
    return [{"title": r.get("title", ""), "url": r["url"], "snippet": r.get("description", "")} for r in results]


if __name__ == "__main__":
    for row in search(" ".join(sys.argv[1:]) or "brave search api alternative"):
        print(row["title"], row["url"], sep="\n  ")
