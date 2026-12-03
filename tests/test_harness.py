"""Offline tests: no network, no keys. Run with `python -m pytest -q`."""
import importlib.util
import io
import json
import py_compile
import sys
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import bench_latency as bench  # noqa: E402

MIGRATIONS = sorted((ROOT / "migrations").glob("*_to_specstream.py"))

# One canned reply per vendor shape, as each vendor documents it.
REPLIES = {
    "specstream_fast": {"data": {"sources": [{"title": "T", "url": "https://a.example", "snippet": "s"}]}},
    "specstream": {"data": {"sources": [{"title": "T", "url": "https://a.example", "snippet": "s"}]}},
    "google_cse": {"items": [{"title": "T", "link": "https://a.example", "snippet": "s", "displayLink": "a.example"}]},
    "exa": {"results": [{"title": "T", "url": "https://a.example", "text": "s"}]},
    "tavily": {"results": [{"title": "T", "url": "https://a.example", "content": "s"}]},
    "firecrawl": {"success": True, "data": {"web": [{"title": "T", "url": "https://a.example", "description": "s"}]}},
    "brave": {"web": {"results": [{"title": "T", "url": "https://a.example", "description": "s"}]}},
    "serpapi": {"organic_results": [{"title": "T", "link": "https://a.example", "snippet": "s"}]},
}


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def captured(monkeypatch):
    """Replace urlopen; record each request and answer with the reply set in `captured.reply`."""
    calls = []

    def fake_urlopen(req, timeout=None):
        url = req if isinstance(req, str) else req.full_url
        headers = {} if isinstance(req, str) else {k.lower(): v for k, v in req.header_items()}
        body = None if isinstance(req, str) else req.data
        calls.append({"url": url, "headers": headers, "body": body})
        return FakeResponse(json.dumps(fake_urlopen.reply).encode())

    fake_urlopen.reply = {}
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    monkeypatch.setenv("SPECSTREAM_API_KEY", "ss_test_key")
    fake_urlopen.calls = calls
    return fake_urlopen


def test_every_file_compiles():
    for path in [ROOT / "bench_latency.py", *MIGRATIONS]:
        py_compile.compile(str(path), doraise=True)


def test_six_migrations_present():
    names = {p.stem for p in MIGRATIONS}
    assert names == {"google_cse_to_specstream", "exa_to_specstream", "tavily_to_specstream",
                     "firecrawl_to_specstream", "serpapi_to_specstream", "brave_to_specstream"}


def _load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# migration file -> (vendor reply shape, expected URL prefix, where the key must go)
MIGRATION_CASES = {
    "google_cse_to_specstream": ("google_cse", "https://api.specstream.ai/customsearch/v1?", ("query", "key")),
    "exa_to_specstream": ("exa", "https://api.specstream.ai/exa/search", ("header", "x-api-key")),
    "tavily_to_specstream": ("tavily", "https://api.specstream.ai/tavily/search", ("header", "authorization")),
    "firecrawl_to_specstream": ("firecrawl", "https://api.specstream.ai/firecrawl/v2/search", ("header", "authorization")),
    "serpapi_to_specstream": ("serpapi", "https://api.specstream.ai/serpapi/search.json?", ("query", "api_key")),
    "brave_to_specstream": ("brave", "https://api.specstream.ai/res/v1/web/search?", ("header", "x-subscription-token")),
}


@pytest.mark.parametrize("stem", sorted(MIGRATION_CASES))
def test_migration_hits_specstream_and_reads_vendor_shape(stem, captured):
    shape, prefix, (where, name) = MIGRATION_CASES[stem]
    captured.reply = REPLIES[shape]
    mod = _load(ROOT / "migrations" / f"{stem}.py")
    rows = mod.search("test query")
    assert rows == [{"title": "T", "url": "https://a.example", "snippet": "s"}]
    sent = captured.calls[-1]
    assert sent["url"].startswith(prefix)
    if where == "query":
        assert urllib.parse.parse_qs(urllib.parse.urlsplit(sent["url"]).query)[name] == ["ss_test_key"]
    else:
        assert "ss_test_key" in sent["headers"][name]


def test_firecrawl_scrape(captured):
    captured.reply = {"success": True, "data": {"markdown": "# Hello"}}
    mod = _load(ROOT / "migrations" / "firecrawl_to_specstream.py")
    assert mod.scrape("https://example.com") == "# Hello"
    assert captured.calls[-1]["url"] == "https://api.specstream.ai/firecrawl/v2/scrape"


@pytest.mark.parametrize("name", sorted(bench.PROVIDERS))
def test_each_provider_builds_and_parses(name):
    prov = bench.PROVIDERS[name]
    method, url, headers, body = prov.build(prov.base, "k", "q")
    assert method in {"GET", "POST"} and url.startswith(prov.base)
    assert (body is None) == (method == "GET")
    rows = prov.parse(REPLIES[name])
    assert rows and rows[0]["title"] == "T" and rows[0]["url"] == "https://a.example"
    assert prov.parse({}) == []
    assert prov.price_per_1k > 0 and prov.price_source.startswith("https://")


def test_dropin_routes_point_at_specstream():
    for prov in bench.PROVIDERS.values():
        if prov.dropin:
            assert prov.dropin.startswith("https://api.specstream.ai")
            _, url, _, _ = prov.build(prov.dropin, "k", "q")
            assert url.startswith("https://api.specstream.ai/")


def test_redact_hides_query_keys():
    url = "https://x.example/search.json?engine=google&q=a&api_key=SECRET&key=SECRET2"
    out = bench.redact(url)
    assert "SECRET" not in out and "api_key=***" in out and "key=***" in out


def test_percentile_nearest_rank():
    vals = [float(v) for v in range(1, 101)]
    assert bench.percentile(vals, 50) == 50.0
    assert bench.percentile(vals, 95) == 95.0
    assert bench.percentile([7.0], 95) == 7.0
    assert bench.percentile([], 50) == 0.0


def test_summary_and_cost():
    recs = [{"provider": "exa", "status": 200, "ms": m, "results": 10, "parsed": 10} for m in (100, 200, 300)]
    recs.append({"provider": "exa", "status": 500, "ms": 50, "results": 0, "parsed": 0})
    (row,) = bench.summarize(recs, {"exa": 7.0})
    assert row["calls"] == 4 and row["ok"] == 3 and row["error_rate"] == 0.25
    assert row["p50_ms"] == 200 and row["schema_parity"] == 1.0
    assert row["usd_this_run"] == pytest.approx(0.021)


def test_key_paths_and_parity():
    assert bench.key_paths({"a": [{"b": 1}], "c": {"d": 2}}) == {"a", "a[].b", "c", "c.d"}
    recs = [{"provider": "tavily", "reply": {"results": [{"title": 1, "url": 2}], "query": "q"}},
            {"provider": "tavily@specstream", "reply": {"results": [{"title": 1, "url": 2}]}}]
    assert bench.parity_report(recs)["tavily"]["missing_on_specstream"] == ["query"]


def test_main_end_to_end_offline(tmp_path, captured, monkeypatch):
    for prov in bench.PROVIDERS.values():
        monkeypatch.delenv(prov.env, raising=False)
    monkeypatch.setenv("SPECSTREAM_API_KEY", "ss_test_key")
    monkeypatch.setenv("TAVILY_API_KEY", "tv_test_key")
    captured.reply = REPLIES["tavily"]
    queries = tmp_path / "q.txt"
    queries.write_text("# comment\nfirst query\nsecond query\n")
    rc = bench.main([str(queries), "--only", "tavily", "--parity", "--out", str(tmp_path / "out"), "--pause", "0"])
    assert rc == 0
    summary = json.loads((tmp_path / "out" / "summary.json").read_text())
    labels = {r["provider"] for r in summary["summary"]}
    assert labels == {"tavily", "tavily@specstream"}
    assert {c["url"].split("/search")[0] for c in captured.calls} == {"https://api.tavily.com", "https://api.specstream.ai/tavily"}
    csv_text = (tmp_path / "out" / "latency.csv").read_text()
    assert "tv_test_key" not in csv_text and "ss_test_key" not in csv_text


def test_main_without_keys_exits_2(tmp_path, monkeypatch):
    for prov in bench.PROVIDERS.values():
        monkeypatch.delenv(prov.env, raising=False)
    q = tmp_path / "q.txt"
    q.write_text("x\n")
    assert bench.main([str(q)]) == 2
