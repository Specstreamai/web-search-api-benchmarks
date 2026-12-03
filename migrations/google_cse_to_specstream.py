"""Google Custom Search JSON API to SpecStream.

Google ends the Custom Search JSON API on January 1, 2027. SpecStream answers the same
GET /customsearch/v1 call in Google's reply shape (items[].title, link, snippet, displayLink).

The one line that changes:
    BASE = "https://www.googleapis.com"      # before
    BASE = "https://api.specstream.ai"       # after, with your SpecStream key as key=

Run:  SPECSTREAM_API_KEY=... python migrations/google_cse_to_specstream.py "your query"
"""
import json
import os
import sys
import urllib.parse
import urllib.request

BASE = os.environ.get("GOOGLE_CSE_BASE_URL", "https://api.specstream.ai")  # was https://www.googleapis.com


def search(query, num=10):
    params = {"key": os.environ["SPECSTREAM_API_KEY"], "q": query, "num": num,
              "cx": os.environ.get("GOOGLE_CSE_CX", "")}
    url = f"{BASE}/customsearch/v1?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=60) as resp:
        reply = json.load(resp)
    return [{"title": i["title"], "url": i["link"], "snippet": i.get("snippet", "")} for i in reply.get("items", [])]


if __name__ == "__main__":
    for row in search(" ".join(sys.argv[1:]) or "google custom search json api replacement"):
        print(row["title"], row["url"], sep="\n  ")
