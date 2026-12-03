"""SerpApi to SpecStream.

SpecStream answers SerpApi's GET /search.json?engine=google in SerpApi's reply shape
(organic_results[].title, link, snippet).

The one line that changes:
    BASE = "https://serpapi.com"                     # before
    BASE = "https://api.specstream.ai/serpapi"       # after, with your SpecStream key as api_key=

Run:  SPECSTREAM_API_KEY=... python migrations/serpapi_to_specstream.py "your query"
"""
import json
import os
import sys
import urllib.parse
import urllib.request

BASE = os.environ.get("SERPAPI_BASE_URL", "https://api.specstream.ai/serpapi")  # was https://serpapi.com


def search(query):
    params = {"engine": "google", "q": query, "api_key": os.environ["SPECSTREAM_API_KEY"]}
    with urllib.request.urlopen(f"{BASE}/search.json?{urllib.parse.urlencode(params)}", timeout=60) as resp:
        reply = json.load(resp)
    return [{"title": r.get("title", ""), "url": r["link"], "snippet": r.get("snippet", "")}
            for r in reply.get("organic_results", [])]


if __name__ == "__main__":
    for row in search(" ".join(sys.argv[1:]) or "serpapi alternative"):
        print(row["title"], row["url"], sep="\n  ")
