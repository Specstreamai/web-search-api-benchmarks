"""Exa to SpecStream.

SpecStream answers Exa's POST /search in Exa's reply shape (results[].title, url, text).

The one line that changes:
    BASE = "https://api.exa.ai"                  # before
    BASE = "https://api.specstream.ai/exa"       # after, with your SpecStream key in x-api-key

Run:  SPECSTREAM_API_KEY=... python migrations/exa_to_specstream.py "your query"
"""
import json
import os
import sys
import urllib.request

BASE = os.environ.get("EXA_BASE_URL", "https://api.specstream.ai/exa")  # was https://api.exa.ai


def search(query, num_results=10):
    req = urllib.request.Request(
        f"{BASE}/search", method="POST",
        data=json.dumps({"query": query, "numResults": num_results}).encode(),
        headers={"x-api-key": os.environ["SPECSTREAM_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        reply = json.load(resp)
    return [{"title": r.get("title", ""), "url": r["url"], "snippet": r.get("text", "")} for r in reply.get("results", [])]


if __name__ == "__main__":
    for row in search(" ".join(sys.argv[1:]) or "exa search api alternative"):
        print(row["title"], row["url"], sep="\n  ")
