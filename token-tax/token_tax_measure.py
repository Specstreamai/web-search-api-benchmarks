"""Token tax: how many reader tokens one web search or page read puts in front of an LLM, and how long it takes.

Same 20 questions, same result count (10), every arm called in the same order for each question:

  SpecStream  /v1/web-search  speed=fast | speed=fast&compact=true | speed=fast&passages=true | speed=default
  SpecStream  /v1/extract     the top fast result, markdown | the same page with the question as `query` (max_chars 4,000)
  Exa         /search         numResults=10 as documented by default (title and url only) | contents.text=true | contents.highlights=true
  Exa         /contents       the same page, text=true | highlights with the question as its query
  Tavily      /search         max_results=10, basic | include_raw_content=true
  Tavily      /extract        the same page | with the question as `query` (chunks_per_source 3, its default)

The questions are a seeded draw of 20 from SimpleQA Verified (google/simpleqa-verified, public, 1,000 questions).
A payload is the whole JSON body the API returned, re-serialized compactly (no indentation), which is what an
agent hands its reader model when it passes a tool result through. Counted three ways: characters, Claude input
tokens (with --claude: Anthropic's free /v1/messages/count_tokens, model claude-sonnet-5-5) and o200k_base tokens
(tiktoken, the GPT-4o/GPT-5 family tokenizer). `gold_in_payload` says whether the gold answer string appears in the payload, so a
small payload that dropped the answer shows as such.

Run it with your own keys in the environment (SPECSTREAM_API_KEY, EXA_API_KEY, TAVILY_API_KEY, and
ANTHROPIC_API_KEY for --claude). Keys are never printed or written to the run folder:
    uv run --with tiktoken python3 -I token_tax_measure.py run --out ./runs/token-tax-YYYYMMDD
    uv run --with tiktoken python3 -I token_tax_measure.py analyze --out ./runs/token-tax-YYYYMMDD
    uv run --with tiktoken --with anthropic python3 -I token_tax_measure.py analyze --claude --out ./runs/token-tax-YYYYMMDD

`run` resumes: a (question, arm) pair already in raw/ is not called again. Raw replies stay in the run folder,
outside git. `analyze` writes summary.json and summary.md beside them. Latency is wall time from the machine that
runs the script, so name it when you quote it.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import random
import statistics
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

SECRETS = Path(os.path.expanduser("~/.config/specstream/secrets"))
SPECSTREAM = "https://api.specstream.ai"
SIMPLEQA_CSV = "https://huggingface.co/datasets/google/simpleqa-verified/resolve/main/simpleqa_verified.csv"
SEED = 20261203
N_QUERIES = 20
NUM = 10
TIMEOUT = 60

SEARCH_ARMS = [
    "ss_fast",
    "ss_fast_compact",
    "ss_fast_passages",
    "ss_default",
    "exa_search",
    "exa_search_text",
    "exa_search_highlights",
    "tavily_search",
    "tavily_search_raw",
]
PAGE_ARMS = ["ss_extract", "ss_extract_query", "exa_contents", "exa_contents_query", "tavily_extract", "tavily_extract_query"]
ARMS = SEARCH_ARMS + PAGE_ARMS


ENV_KEYS = {"bench-api.key": "SPECSTREAM_API_KEY", "exa.key": "EXA_API_KEY", "tavily": "TAVILY_API_KEY", "anthropic-bench.key": "ANTHROPIC_API_KEY"}


def _key(name: str) -> str:
    env = os.environ.get(ENV_KEYS.get(name, ""), "").strip()
    if env:
        return env
    text = (SECRETS / name).read_text().strip()
    # A file may hold NAME=value; take the value.
    return text.split("=", 1)[1].strip().strip('"') if "=" in text.splitlines()[0] else text


def _http(method: str, url: str, headers: dict, body: dict | None = None) -> tuple[int, bytes, float]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", "User-Agent": "specstream-token-tax/1", **headers})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read()
            status = resp.status
    except urllib.error.HTTPError as err:
        raw, status = err.read(), err.code
    return status, raw, (time.perf_counter() - t0) * 1000


def questions() -> list[dict]:
    raw = urllib.request.urlopen(SIMPLEQA_CSV, timeout=120).read().decode("utf-8")
    rows = list(csv.DictReader(io.StringIO(raw)))
    pick = random.Random(SEED).sample(rows, N_QUERIES)
    out = []
    for row in pick:
        qid = row.get("original_index") or row.get("id") or str(rows.index(row))
        out.append({"id": str(qid), "question": row["problem"], "gold": row["answer"]})
    return out


def call(arm: str, q: dict, top_url: str | None, keys: dict) -> tuple[int, bytes, float]:
    question = q["question"]
    ss = {"Authorization": f"Bearer {keys['ss']}"}
    if arm.startswith("ss_") and not arm.startswith("ss_extract"):
        params = {"q": question}
        params.update(
            {
                "ss_fast": {"speed": "fast"},
                "ss_fast_compact": {"speed": "fast", "compact": "true"},
                "ss_fast_passages": {"speed": "fast", "passages": "true"},
                "ss_default": {"speed": "default"},
            }[arm]
        )
        return _http("GET", f"{SPECSTREAM}/v1/web-search?{urllib.parse.urlencode(params)}", ss)
    if arm == "ss_extract":
        return _http("POST", f"{SPECSTREAM}/v1/extract", ss, {"urls": [top_url], "format": "markdown"})
    if arm == "ss_extract_query":
        return _http("POST", f"{SPECSTREAM}/v1/extract", ss, {"urls": [top_url], "format": "markdown", "query": question, "max_chars": 4000})
    exa = {"x-api-key": keys["exa"]}
    if arm == "exa_search":
        return _http("POST", "https://api.exa.ai/search", exa, {"query": question, "numResults": NUM})
    if arm == "exa_search_text":
        return _http("POST", "https://api.exa.ai/search", exa, {"query": question, "numResults": NUM, "contents": {"text": True}})
    if arm == "exa_search_highlights":
        return _http("POST", "https://api.exa.ai/search", exa, {"query": question, "numResults": NUM, "contents": {"highlights": True}})
    if arm == "exa_contents":
        return _http("POST", "https://api.exa.ai/contents", exa, {"urls": [top_url], "text": True})
    if arm == "exa_contents_query":
        return _http("POST", "https://api.exa.ai/contents", exa, {"urls": [top_url], "highlights": {"query": question}})
    tav = {"Authorization": f"Bearer {keys['tavily']}"}
    if arm == "tavily_search":
        return _http("POST", "https://api.tavily.com/search", tav, {"query": question, "max_results": NUM, "search_depth": "basic"})
    if arm == "tavily_search_raw":
        return _http("POST", "https://api.tavily.com/search", tav, {"query": question, "max_results": NUM, "search_depth": "basic", "include_raw_content": True})
    if arm == "tavily_extract":
        return _http("POST", "https://api.tavily.com/extract", tav, {"urls": [top_url]})
    if arm == "tavily_extract_query":
        return _http("POST", "https://api.tavily.com/extract", tav, {"urls": [top_url], "query": question, "chunks_per_source": 3})
    raise ValueError(arm)


def top_url_of(raw: bytes) -> str | None:
    try:
        body = json.loads(raw)
    except ValueError:
        return None
    body = body.get("data", body)
    for src in body.get("sources") or body.get("results") or []:
        url = src.get("url")
        if url:
            return url
    return None


def cmd_run(out: Path, arms: list[str]) -> None:
    keys = {"ss": _key("bench-api.key"), "exa": _key("exa.key"), "tavily": _key("tavily")}
    (out / "raw").mkdir(parents=True, exist_ok=True)
    qpath = out / "questions.json"
    if not qpath.exists():
        qpath.write_text(json.dumps(questions(), indent=1, ensure_ascii=False))
    qs = json.loads(qpath.read_text())
    log = out / "calls.jsonl"
    for i, q in enumerate(qs):
        top_url = None
        for arm in arms:
            path = out / "raw" / f"{q['id']}.{arm}.json"
            if path.exists():
                if arm == "ss_fast":
                    top_url = top_url_of(path.read_bytes())
                continue
            if arm in PAGE_ARMS and not top_url:
                continue
            status, raw, ms = call(arm, q, top_url, keys)
            if status != 200:
                # Not stored, so a rerun tries again; the log keeps the failure with its first bytes.
                with log.open("a") as f:
                    f.write(json.dumps({"id": q["id"], "arm": arm, "status": status, "ms": round(ms, 1), "error": raw[:300].decode("utf-8", "replace"), "at": time.time()}) + "\n")
                print(f"{i + 1:02d} {arm:18s} HTTP {status}", file=sys.stderr)
                continue
            path.write_bytes(raw)
            with log.open("a") as f:
                f.write(json.dumps({"id": q["id"], "arm": arm, "status": status, "ms": round(ms, 1), "bytes": len(raw), "url": top_url if arm in PAGE_ARMS else None, "at": time.time()}) + "\n")
            if arm == "ss_fast":
                top_url = top_url_of(raw)
            print(f"{i + 1:02d} {arm:18s} {len(raw):>8d} B {ms:>8.0f} ms", file=sys.stderr)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in text).split())


def _pct(values: list[float], p: float) -> float:
    values = sorted(values)
    if not values:
        return float("nan")
    k = (len(values) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def cmd_analyze(out: Path, claude: bool) -> None:
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    client = None
    if claude:
        import anthropic

        client = anthropic.Anthropic(api_key=_key("anthropic-bench.key"))
    cache_path = out / "claude_tokens.json"
    claude_cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    qs = {q["id"]: q for q in json.loads((out / "questions.json").read_text())}
    ms_by: dict[tuple[str, str], float] = {}
    for line in (out / "calls.jsonl").read_text().splitlines():
        rec = json.loads(line)
        if rec["status"] == 200:
            ms_by[(rec["id"], rec["arm"])] = rec["ms"]

    per_arm: dict[str, list[dict]] = {arm: [] for arm in ARMS}
    for path in sorted((out / "raw").glob("*.json")):
        qid, arm = path.name[: -len(".json")].split(".", 1)
        body = json.loads(path.read_bytes())
        payload = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
        ck = f"{qid}.{arm}"
        if client and ck not in claude_cache:
            claude_cache[ck] = client.messages.count_tokens(model="claude-sonnet-5-5", messages=[{"role": "user", "content": payload}]).input_tokens
            cache_path.write_text(json.dumps(claude_cache))
        per_arm[arm].append(
            {
                "id": qid,
                "chars": len(payload),
                "claude_tokens": claude_cache.get(ck),
                "o200k_tokens": len(enc.encode(payload)),
                "ms": ms_by.get((qid, arm)),
                "gold_in_payload": _norm(qs[qid]["gold"]) in _norm(payload),
            }
        )

    summary = {"run": out.name, "questions": len(qs), "result_count": NUM, "tokenizer": "o200k_base" + (" and Claude count_tokens (claude-sonnet-5-5)" if client else ""), "arms": {}}
    for arm, rows in per_arm.items():
        if not rows:
            continue
        ms = [r["ms"] for r in rows if r["ms"] is not None]
        summary["arms"][arm] = {
            "calls": len(rows),
            "median_chars": statistics.median(r["chars"] for r in rows),
            "mean_chars": round(statistics.mean(r["chars"] for r in rows)),
            "median_claude_tokens": statistics.median(r["claude_tokens"] for r in rows) if client else None,
            "mean_claude_tokens": round(statistics.mean(r["claude_tokens"] for r in rows)) if client else None,
            "median_o200k_tokens": statistics.median(r["o200k_tokens"] for r in rows),
            "mean_o200k_tokens": round(statistics.mean(r["o200k_tokens"] for r in rows)),
            "median_ms": round(statistics.median(ms)) if ms else None,
            "p90_ms": round(_pct(ms, 0.9)) if ms else None,
            "gold_in_payload": sum(r["gold_in_payload"] for r in rows),
        }
    (out / "per_call.json").write_text(json.dumps(per_arm, indent=1))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))

    lines = [
        f"# Token tax, {len(qs)} SimpleQA Verified questions, {NUM} results a search",
        "",
        "| Arm | Calls | Median o200k tokens | Mean o200k tokens | Median Claude tokens | Median chars | Median ms | p90 ms | Gold answer in payload |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for arm, s in summary["arms"].items():
        lines.append(
            f"| {arm} | {s['calls']} | {s['median_o200k_tokens']:,.0f} | {s['mean_o200k_tokens']:,} | {s['median_claude_tokens'] if s['median_claude_tokens'] is not None else 'not counted'} | {s['median_chars']:,.0f} | {s['median_ms']} | {s['p90_ms']} | {s['gold_in_payload']}/{s['calls']} |"
        )
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["run", "analyze", "questions"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--claude", action="store_true", help="also count Claude tokens with Anthropic's free count_tokens (key: anthropic-bench.key)")
    ap.add_argument("--arms", default=",".join(ARMS), help="comma separated subset, in call order")
    args = ap.parse_args()
    out = Path(os.path.expanduser(args.out))
    out.mkdir(parents=True, exist_ok=True)
    if args.command == "questions":
        (out / "questions.json").write_text(json.dumps(questions(), indent=1, ensure_ascii=False))
        print(out / "questions.json")
    elif args.command == "run":
        cmd_run(out, [a for a in args.arms.split(",") if a])
    else:
        cmd_analyze(out, args.claude)


if __name__ == "__main__":
    main()
