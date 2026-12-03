"""Tavily to SpecStream.

SpecStream answers Tavily's POST /search in Tavily's reply shape (results[].title, url, content).

The one line that changes:
    BASE = "https://api.tavily.com"                 # before
    BASE = "https://api.specstream.ai/tavily"       # after, with your SpecStream key as the Bearer token

Run:  SPECSTREAM_API_KEY=... python migrations/tavily_to_specstream.py "your query"
"""
import json
import os
import sys
import urllib.request

BASE = os.environ.get("TAVILY_BASE_URL", "https://api.specstream.ai/tavily")  # was https://api.tavily.com


def search(query, max_results=10):
    req = urllib.request.Request(
        f"{BASE}/search", method="POST",
        data=json.dumps({"query": query, "max_results": max_results}).encode(),
        headers={"Authorization": f"Bearer {os.environ['SPECSTREAM_API_KEY']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        reply = json.load(resp)
    return [{"title": r.get("title", ""), "url": r["url"], "snippet": r.get("content", "")} for r in reply.get("results", [])]


if __name__ == "__main__":
    for row in search(" ".join(sys.argv[1:]) or "tavily search api alternative"):
        print(row["title"], row["url"], sep="\n  ")
