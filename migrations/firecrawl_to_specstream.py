"""Firecrawl to SpecStream.

SpecStream answers Firecrawl's POST /v2/search and POST /v2/scrape in Firecrawl's reply shape.

The one line that changes:
    BASE = "https://api.firecrawl.dev"                 # before
    BASE = "https://api.specstream.ai/firecrawl"       # after, with your SpecStream key as the Bearer token

Run:  SPECSTREAM_API_KEY=... python migrations/firecrawl_to_specstream.py "your query"
      SPECSTREAM_API_KEY=... python migrations/firecrawl_to_specstream.py --scrape https://example.com
"""
import json
import os
import sys
import urllib.request

BASE = os.environ.get("FIRECRAWL_BASE_URL", "https://api.specstream.ai/firecrawl")  # was https://api.firecrawl.dev


def _post(path, body):
    req = urllib.request.Request(
        f"{BASE}{path}", method="POST", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['SPECSTREAM_API_KEY']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def search(query, limit=10):
    reply = _post("/v2/search", {"query": query, "limit": limit})
    web = (reply.get("data") or {}).get("web", [])
    return [{"title": r.get("title", ""), "url": r["url"], "snippet": r.get("description", "")} for r in web]


def scrape(url):
    reply = _post("/v2/scrape", {"url": url, "formats": ["markdown"]})
    return (reply.get("data") or {}).get("markdown", "")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--scrape"]:
        print(scrape(sys.argv[2]))
    else:
        for row in search(" ".join(sys.argv[1:]) or "firecrawl search api alternative"):
            print(row["title"], row["url"], sep="\n  ")
