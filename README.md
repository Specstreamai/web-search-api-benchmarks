# Web search API benchmark, December 2026: curl and Python harnesses for cost, latency, schema parity and EU data location

The harness in this repository is `bench.sh` (curl and jq). Run it with your own keys and queries:

```bash
export SPECSTREAM_API_KEY=...   # plus any of the other providers' keys you hold
RUNS=2 ./bench.sh queries.txt urls.txt
```

Or the Python harness, standard library only, which adds Google Custom Search and SerpApi and checks drop-in schema parity:

```bash
python bench_latency.py queries.txt --runs 3            # every provider you hold a key for
python bench_latency.py queries.txt --parity             # each vendor call, and the same call on SpecStream
```

Moving off Google Custom Search, Exa, Tavily, Firecrawl, SerpApi or Brave? Each has a runnable one line swap in [migrations/](migrations/), and [GOOGLE_CSE_MIGRATION.md](GOOGLE_CSE_MIGRATION.md) covers Google in Python, Node and curl. Get a SpecStream key at [specstream.ai/search-api](https://specstream.ai/search-api).

Most web search API comparisons quote prices from memory and latency from a launch post. This one gives you a script instead. It calls seven APIs with the same queries, writes every call to a CSV, and prints p50 and p95 latency, the cost per 1,000 calls, and how many results come back as clean text a program can use. The prices, endpoints and privacy terms below were read on each vendor's own pages on December 2, 2026, and each one links to the page it came from.

SpecStream is the live web data engine: search, extract, Deep Search and monitoring through one API and MCP server. This article covers two parts of it, the Search API and the Extract API. Our own numbers come first, because they're the ones we can measure in production.

## SpecStream's numbers

The Search API is `GET https://api.specstream.ai/v1/web-search`. A call of up to 10 results costs $5 per 1,000, and $1 per 1,000 on the fast tier (`speed=fast`). Over 6,548 live fast tier calls in the 7 days to December 1, 2026, the median latency was 937 ms. Each search runs on the live web and on our own index of 6.77 billion pages, held on 12 nodes in Frankfurt, at the same time.

The Extract API is `POST https://api.specstream.ai/v1/extract` and costs $0.80 per 1,000 pages. A page that gives no text is not charged.

On accuracy, the Search API is first on the public benchmarks we ran, with scores and method at [specstream.ai/benchmarks](https://specstream.ai/benchmarks):

| Benchmark | SpecStream | Rivals as listed on the same page |
|---|---|---|
| WideSearch 200x4, Avg@4 item F1 | 57.32% (Avg@4 success rate 7.00%) | Exa 56.1%, Tavily 55.9%, Brave 54.8%, Parallel 53.7% |
| SimpleQA Verified, 100 question sample | 99 | Parallel Advanced 97, Tavily 92, Exa Auto 91 |
| FRAMES | 90.78% | |
| Seal-0 | 66.7% | Parallel Ultra 8x 56.8, Exa Research Pro 45.0, Tavily Research 24 |
| Seal-Hard | 71.26% | Parallel 70.1% |
| FinSearchComp Global T3 | 60.7% | Parallel Ultra 46.4%, Tavily 36.9%, Exa 26.2% |
| cloro FreshQA | 84.9%, tied first | Brave 84.9%, Exa 83.0%, Parallel 82.7%, Tavily 81.8% |

On the full 1,000 questions of SimpleQA Verified the F score is 97.9. The rival figures are each vendor's best published score as the benchmarks page lists them.

## Token tax: what the reply costs your model

The search price is only part of the bill. An agent hands the reply to its model, and every token in it is paid again as input. On December 3, 2026 we measured that on 20 SimpleQA Verified questions, 300 calls across 15 call types with 0 failures, and published the script and results in [token-tax/](token-tax/).

* Search with page text: Exa sends 13.0x and Tavily 17.1x the tokens of SpecStream compact (means of 56,230 and 73,624 against 4,312 o200k tokens). With Claude Sonnet 5.5 reading the reply, the search plus reader cost is about $9.60 per 1,000 searches on SpecStream compact, about $119 on Exa and about $155 on Tavily. The answer was present in the reply on 15, 19 and 16 of 20 questions.
* Reading one page with the question: SpecStream extract with `query` sends 1,074 tokens, 3.7x fewer than a full page read on Exa `/contents` at 4,008 and 7.9x fewer than Tavily `/extract` at 8,431. Exa's and Tavily's own question focused reads send fewer still, 538 and 532 tokens, with the answer present on 9 and 10 of 20 pages against 11 for SpecStream.

The full table, including how often the answer was still in the reply, is in [token-tax/README.md](token-tax/README.md). Price your own volume with the [token tax calculator](https://specstream.ai/tools/token-tax-calculator); the parameters are documented at [specstream.ai/docs/web-search](https://specstream.ai/docs/web-search).

## What each call costs

Every row is the price of one call of up to 10 results, read on the vendor's pricing page on December 2, 2026. The harness uses this table, and each row matches the exact call the script sends.

| Provider and call | USD per 1,000 calls | Source, read Dec 2, 2026 |
|---|---|---|
| SpecStream Search API, fast tier (`speed=fast`) | $1.00 | [specstream.ai/agents.md](https://specstream.ai/agents.md) |
| SpecStream Search API, default tier | $5.00 | [specstream.ai/agents.md](https://specstream.ai/agents.md) |
| Exa `/search`, type `auto`, no contents | $7.00 ($4.00 for `lite`) | [exa.ai/pricing](https://exa.ai/pricing) |
| Tavily `/search`, `basic` | $8.00 (1 credit at $0.008 pay as you go; `advanced` is 2 credits) | [tavily.com/pricing](https://www.tavily.com/pricing), [docs.tavily.com API credits](https://docs.tavily.com/documentation/api-credits) |
| Brave Search API, Search plan | $5.00 | [brave.com/search/api](https://brave.com/search/api/) |
| Serper, Starter pack ($50 for 50,000 credits) | $1.00 (the 12.5M credit pack is $0.30) | [serper.dev](https://serper.dev/) |
| Parallel Search, `fast` or `turbo` | $1.00 | [docs.parallel.ai pricing](https://docs.parallel.ai/getting-started/pricing) |
| Parallel Search, `basic` or `advanced` | $5.00 | [docs.parallel.ai pricing](https://docs.parallel.ai/getting-started/pricing) |
| Google Custom Search JSON API | $5.00 (100 free a day, at most 10,000 a day; closed to new customers, ends January 1, 2027), read Dec 3 | [developers.google.com custom search overview](https://developers.google.com/custom-search/v1/overview) |
| SerpApi, Starter plan ($25 a month for 1,000 searches) | $25.00 ($15.00 on Developer, $75 for 5,000), read Dec 3 | [serpapi.com/pricing](https://serpapi.com/pricing) |
| Firecrawl `/v2/search`, Standard plan | $1.98 (2 credits per 10 results; $99 a month buys 100,000 credits, used in full) | [firecrawl.dev/pricing](https://www.firecrawl.dev/pricing) |

Firecrawl's Hobby plan ($19 for 5,000 credits) works out to $7.60 per 1,000 searches by the same sum, and plan credits don't roll over.

Text costs extra at some of these. Exa charges $1 per 1,000 pages for each content type you add to a search (text and highlights count as two). For reading pages, the per 1,000 prices are:

| Provider | USD per 1,000 pages | Source, read Dec 2, 2026 |
|---|---|---|
| SpecStream Extract API | $0.80 | [specstream.ai/agents.md](https://specstream.ai/agents.md) |
| Exa `/contents` | $1.00 per content type | [exa.ai/pricing](https://exa.ai/pricing) |
| Parallel Extract | $1.00 per 1,000 URLs | [parallel.ai/pricing](https://parallel.ai/pricing) |
| Tavily extract, basic | $1.60 (1 credit per 5 successful URLs at $0.008) | [docs.tavily.com API credits](https://docs.tavily.com/documentation/api-credits) |
| Firecrawl scrape, Standard plan | $0.99 (1 credit per page, plan used in full) | [firecrawl.dev/pricing](https://www.firecrawl.dev/pricing) |

SpecStream also reads pages first on TRACE Extract v6, at 88.51% across 2,527 URLs ([specstream.ai/benchmarks](https://specstream.ai/benchmarks)).

## Link graph, DORA and pay per call

The same key reads SpecStream's own web index, with no live crawl. Prices from [specstream.ai/agents.md](https://specstream.ai/agents.md), read Dec 3, 2026:

| Call | USD |
|---|---|
| `GET /v1/authority`: authority score, rank and referring domains across 223.9M scored domains | $0.50 per 1,000 calls of 1 to 10 domains, $2 per 1,000 calls of 11 to 100 |
| `GET /v1/backlinks`: inbound or outbound referring domains or linking pages | $4 per 1,000 calls |
| `GET /v1/data/dora/subprocessors`: a vendor's sub-processors as DORA Register of Information rows | $0.05 a lookup |

An agent with no account pays per call in USDC with x402: 18 routes (search, extract, link graph, DORA and datasets) are listed at [api.specstream.ai/.well-known/x402](https://api.specstream.ai/.well-known/x402). A new account gets $2 of credit with no card, which is 2,000 fast searches or 2,500 pages.

## Latency the vendors publish

We have not measured the other six APIs, so this article gives no rival latency of our own. Here is what each vendor publishes, and the harness below measures all of them on your queries from your network.

| Provider | Published latency | Source, read Dec 2, 2026 |
|---|---|---|
| SpecStream Search API, fast tier | median 937 ms over 6,548 live calls, 7 days to Dec 1, 2026 | [specstream.ai/agents.md](https://specstream.ai/agents.md) |
| Parallel Search | 200 ms to 3 s across all modes; Extract 1 to 20 s | [docs.parallel.ai pricing](https://docs.parallel.ai/getting-started/pricing) |
| Serper | "1 to 2 seconds" for Google results | [serper.dev](https://serper.dev/) |
| Exa Search | not stated on the pricing page | [exa.ai/pricing](https://exa.ai/pricing) |
| Tavily | not stated on the pricing page; each reply carries `response_time` | [tavily.com/pricing](https://www.tavily.com/pricing) |
| Brave web search | not stated for web search | [brave.com/search/api](https://brave.com/search/api/) |
| Firecrawl | not stated on the pricing page | [firecrawl.dev/pricing](https://www.firecrawl.dev/pricing) |

## Where the company is and where the data goes

For a team under GDPR or DORA, the questions are where the vendor is incorporated, where a query is processed, and how long it's kept. Each row comes from the vendor's own privacy or trust page. Where the page doesn't say, the cell says so.

| Provider | Company and seat | Where data is processed | Retention of queries |
|---|---|---|---|
| SpecStream | SpecStream SAS, Narbonne, France | Hosting and databases in the EU; index on 12 nodes at IONOS Cloud in Frankfurt; EU only egress per API key, so searches leave only from our Frankfurt servers | Zero retention per API key: no request text and no answer kept after the reply. Subprocessor table in the DPA, by service, location and safeguard |
| Exa | Exa Labs Inc., San Francisco | Not stated on site; US and EU subprocessor lists on request | Zero data retention plans through sales; on default plans, anonymized data is used to improve models |
| Tavily | AlphaAI Technologies Inc. d/b/a Tavily, New York | United States; SCCs for EEA and UK enterprise transfers | "For the period necessary to provide and improve the Services"; no zero retention option named |
| Brave | Brave Software Inc, United States | Not stated on site; subprocessors in the DPA annex | Query logs kept up to 90 days for billing; zero data retention for Enterprise clients |
| Serper | Not stated on site | Not stated on site; data may be transferred outside the EEA under SCCs | Most personal data kept while the account exists |
| Parallel | Parallel Web Systems, Inc., Palo Alto | Not stated in general; an EU endpoint for business customers processes Search requests in the EU | On the EU endpoint, request and response content is not retained; otherwise "as long as necessary" |
| Firecrawl | SideGuide Technologies Inc. d/b/a Firecrawl, Delaware | Servers in the United States | Kept until you ask in writing for deletion |

Sources, all read Dec 2, 2026: [SpecStream EU guide](https://specstream.ai/blog/eu-sovereign-gdpr-web-search-api-dora-2026) and [agents.md](https://specstream.ai/agents.md), [Exa privacy](https://exa.ai/privacy-policy) and [trust center](https://trust.exa.ai), [Tavily privacy](https://www.tavily.com/privacy), [Brave Search API privacy](https://api-dashboard.search.brave.com/privacy-policy), [Serper privacy](https://serper.dev/privacy), [Parallel privacy](https://parallel.ai/privacy-policy), [Firecrawl privacy](https://www.firecrawl.dev/privacy-policy).

On SpecStream, both settings are fields on the key. You set `"zero_retention": true` and `"eu_egress_only": true` when you create it with `POST /v1/account/keys`, or later with `PATCH /v1/account/keys/{id}`, and `GET /v1/account/keys` shows them. A zero retention search is not in the account's history and its log lines carry no query text. The charge record keeps only the account, the key, the request ID, the price and the time.

## The method

The harness measures four things.

1. **Cost per 1,000.** The list price of the exact call sent, from the table at the top of the script. It also prints cost per 1,000 successful calls, so an API that fails 5% of the time pays for it in the number.
2. **Latency.** curl's `time_total` for every call, from your machine, with p50 and p95 by nearest rank over the calls that returned HTTP 200. Run at least 50 queries with `RUNS=2` or more before you read p95.
3. **Structured extraction.** For each result, does the reply carry a title, a URL and at least `MIN_TEXT` characters (200 by default) of text with no HTML tags in it? The summary prints the share of results that pass. This is the text a program can pass on without cleaning it.
4. **EU data location.** This one isn't a timing, so it's the table above, read from each vendor's pages, with a link on every row.

Every provider gets the same queries in the same order, one call at a time, with a short pause between calls. A provider whose key isn't set is skipped.

## The harness

Save this as `bench.sh`. It needs bash (3.2 or later, so the macOS default works), curl, jq, awk and sort.

```bash
#!/usr/bin/env bash
# bench.sh: web search API benchmark (cost, latency, extraction).
# Usage: RUNS=2 ./bench.sh queries.txt [urls.txt]
# Keys come from env vars; a provider without a key is skipped.
set -u

QUERIES=${1:-queries.txt}
URLS=${2:-}
RUNS=${RUNS:-1}
OUT=${OUT:-out}
MIN_TEXT=${MIN_TEXT:-200}
PAUSE=${PAUSE:-0.2}
CSV="$OUT/results.csv"
PROVIDERS="specstream specstream_fast exa tavily brave serper parallel parallel_fast firecrawl"

# USD per 1,000 calls of up to 10 results (extract: per 1,000 pages).
# Read on each vendor's pricing page, Dec 2, 2026. Each row matches the call in call().
price() {
  case "$1" in
    specstream)         echo 5.00 ;;  # GET /v1/web-search, default tier
    specstream_fast)    echo 1.00 ;;  # GET /v1/web-search, speed=fast
    specstream_extract) echo 0.80 ;;  # POST /v1/extract, per page
    exa)                echo 7.00 ;;  # type auto, no contents
    tavily)             echo 8.00 ;;  # search_depth basic: 1 credit x $0.008
    brave)              echo 5.00 ;;  # Search plan
    serper)             echo 1.00 ;;  # Starter: $50 for 50,000 credits
    parallel)           echo 5.00 ;;  # mode basic
    parallel_fast)      echo 1.00 ;;  # mode fast
    firecrawl)          echo 1.98 ;;  # Standard: $99 / 100,000 credits, 2 credits per search
    *)                  echo 0 ;;
  esac
}

key_for() {
  case "$1" in
    specstream*) echo "${SPECSTREAM_API_KEY:-}" ;;
    exa)         echo "${EXA_API_KEY:-}" ;;
    tavily)      echo "${TAVILY_API_KEY:-}" ;;
    brave)       echo "${BRAVE_API_KEY:-}" ;;
    serper)      echo "${SERPER_API_KEY:-}" ;;
    parallel*)   echo "${PARALLEL_API_KEY:-}" ;;
    firecrawl)   echo "${FIRECRAWL_API_KEY:-}" ;;
  esac
}

# One call. Writes the body to $3, prints "http_code time_total".
call() {
  local p=$1 q=$2 f=$3 k
  k=$(key_for "$p")
  local W=(-sS -o "$f" -w '%{http_code} %{time_total}' --max-time 60)
  case "$p" in
    specstream)
      curl "${W[@]}" -G https://api.specstream.ai/v1/web-search \
        -H "Authorization: Bearer $k" --data-urlencode "q=$q" -d num=10 ;;
    specstream_fast)
      curl "${W[@]}" -G https://api.specstream.ai/v1/web-search \
        -H "Authorization: Bearer $k" --data-urlencode "q=$q" -d num=10 -d speed=fast ;;
    specstream_extract)
      curl "${W[@]}" -X POST https://api.specstream.ai/v1/extract \
        -H "Authorization: Bearer $k" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg u "$q" '{urls: [$u], format: "markdown"}')" ;;
    exa)
      curl "${W[@]}" -X POST https://api.exa.ai/search \
        -H "x-api-key: $k" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg q "$q" '{query: $q, type: "auto", numResults: 10}')" ;;
    tavily)
      curl "${W[@]}" -X POST https://api.tavily.com/search \
        -H "Authorization: Bearer $k" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg q "$q" '{query: $q, search_depth: "basic", max_results: 10}')" ;;
    brave)
      curl "${W[@]}" -G https://api.search.brave.com/res/v1/web/search \
        -H 'Accept: application/json' -H "X-Subscription-Token: $k" \
        --data-urlencode "q=$q" -d count=10 ;;
    serper)
      curl "${W[@]}" -X POST https://google.serper.dev/search \
        -H "X-API-KEY: $k" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg q "$q" '{q: $q}')" ;;
    parallel|parallel_fast)
      local mode=basic; [ "$p" = parallel_fast ] && mode=fast
      curl "${W[@]}" -X POST https://api.parallel.ai/v1/search \
        -H "x-api-key: $k" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg q "$q" --arg m "$mode" \
              '{objective: $q, search_queries: [$q], mode: $m, advanced_settings: {max_results: 10}}')" ;;
    firecrawl)
      curl "${W[@]}" -X POST https://api.firecrawl.dev/v2/search \
        -H "Authorization: Bearer $k" -H 'Content-Type: application/json' \
        -d "$(jq -nc --arg q "$q" '{query: $q, limit: 10}')" ;;
  esac
}

# jq program that maps each reply to [{t: title, u: url, x: text}].
items_jq() {
  case "$1" in
    specstream|specstream_fast) echo '[.data.sources[]? | {t: .title, u: .url, x: (.snippet // "")}]' ;;
    specstream_extract) echo '[.data.results[]? | select(.status == "ok") | {t: (.title // ""), u: .url, x: (.text // "")}]' ;;
    exa)       echo '[.results[]? | {t: .title, u: .url, x: (.text // ((.highlights // []) | join(" ")))}]' ;;
    tavily)    echo '[.results[]? | {t: .title, u: .url, x: (.content // "")}]' ;;
    brave)     echo '[.web.results[]? | {t: .title, u: .url, x: (.description // "")}]' ;;
    serper)    echo '[.organic[]? | {t: .title, u: .link, x: (.snippet // "")}]' ;;
    parallel*) echo '[.results[]? | {t: .title, u: .url, x: ((.excerpts // []) | join(" "))}]' ;;
    firecrawl) echo '[.data.web[]? | {t: .title, u: .url, x: (.markdown // .description // "")}]' ;;
  esac
}

i=0
run_one() {
  local p=$1 q=$2 f out code t ms n
  i=$((i + 1))
  f="$OUT/raw/${p}__$i.json"
  out=$(call "$p" "$q" "$f") || true
  code=${out%% *}; t=${out##* }
  [ -n "$code" ] || code=000
  ms=$(awk -v t="${t:-0}" 'BEGIN { printf "%d", t * 1000 }')
  [ -s "$f" ] || echo '{}' > "$f"
  n=$(jq "$(items_jq "$p") | length" "$f" 2>/dev/null) || n=0
  q=${q//,/ }; q=${q//\"/}
  echo "$p,$q,$ms,$code,$n" >> "$CSV"
  sleep "$PAUSE"
}

pct() {  # nearest rank: pct <0..1> <count> <sorted values>
  [ "$2" -gt 0 ] || { echo NA; return; }
  printf '%s\n' "$3" | awk -v q="$1" -v n="$2" \
    'BEGIN { k = int(q * n); if (k < q * n) k++; if (k < 1) k = 1 } NR == k { print; exit }'
}

clean_share() {  # share of results with title, url, >= MIN_TEXT chars and no HTML tags
  local p=$1
  ls "$OUT"/raw/"${p}"__*.json > /dev/null 2>&1 || { echo NA; return; }
  jq -rs --argjson m "$MIN_TEXT" "[ .[] | $(items_jq "$p") | .[] ] |
    if length == 0 then \"NA\" else
      ((map(select((.t // \"\") != \"\" and (.u // \"\") != \"\"
                   and ((.x // \"\") | length) >= \$m
                   and ((.x // \"\") | test(\"<[a-zA-Z/][^>]*>\") | not))) | length)
       * 100 / length | floor | tostring) + \"%\" end" "$OUT"/raw/"${p}"__*.json
}

summary() {
  echo "provider,calls,ok,p50_ms,p95_ms,mean_results,usd_per_1000,usd_per_1000_ok,clean_share"
  for p in $(tail -n +2 "$CSV" | cut -d, -f1 | sort -u); do
    local lat calls ok pr
    lat=$(awk -F, -v p="$p" 'NR > 1 && $1 == p && $4 == 200 { print $3 }' "$CSV" | sort -n)
    calls=$(awk -F, -v p="$p" 'NR > 1 && $1 == p' "$CSV" | wc -l | tr -d ' ')
    ok=$(printf '%s\n' "$lat" | grep -c . || true)
    pr=$(price "$p")
    echo "$p,$calls,$ok,$(pct 0.50 "$ok" "$lat"),$(pct 0.95 "$ok" "$lat")," \
"$(awk -F, -v p="$p" 'NR > 1 && $1 == p && $4 == 200 { s += $5; n++ } END { if (n) printf "%.1f", s / n; else print "NA" }' "$CSV")," \
"$pr,$(awk -v pr="$pr" -v c="$calls" -v o="$ok" 'BEGIN { if (o) printf "%.2f", pr * c / o; else print "NA" }'),$(clean_share "$p")" | tr -d ' '
  done
}

mkdir -p "$OUT/raw"
echo "provider,query,ms,http_status,n_results" > "$CSV"
for r in $(seq "$RUNS"); do
  while IFS= read -r q <&3 || [ -n "$q" ]; do
    [ -n "$q" ] || continue
    for p in $PROVIDERS; do
      [ -n "$(key_for "$p")" ] && run_one "$p" "$q"
    done
  done 3< "$QUERIES"
  if [ -n "$URLS" ] && [ -n "${SPECSTREAM_API_KEY:-}" ]; then
    while IFS= read -r u <&3 || [ -n "$u" ]; do
      [ -n "$u" ] && run_one specstream_extract "$u"
    done 3< "$URLS"
  fi
done

summary | tee "$OUT/summary.csv" | column -s, -t
```

A `queries.txt` to start with, one query per line. Mix short lookups with questions that need a fresh page, and write your own for the domain you ship in:

```text
DORA register of information deadline 2026
latest stable release of PostgreSQL
ECB deposit facility rate December 2026
who founded Mistral AI and when
EU AI Act general purpose model obligations start date
CVE affecting OpenSSL published this month
population of Lyon 2025 estimate
Python 3.14 release date
IONOS Cloud Frankfurt data center certifications
best practices for idempotency keys in REST APIs
```

Run it with the keys you have:

```bash
export SPECSTREAM_API_KEY=...   # any of these can be left unset
export EXA_API_KEY=... TAVILY_API_KEY=... BRAVE_API_KEY=...
export SERPER_API_KEY=... PARALLEL_API_KEY=... FIRECRAWL_API_KEY=...
chmod +x bench.sh
RUNS=3 ./bench.sh queries.txt urls.txt
```

The second argument is optional. With a `urls.txt` of one URL per line, the script also times the SpecStream Extract API, one page per call, and counts the pages that came back with status `ok` and clean text.

You get `out/results.csv` with one row per call (`provider,query,ms,http_status,n_results`), every raw reply in `out/raw/`, and `out/summary.csv` with one row per provider: calls, successful calls, p50 and p95 in ms, mean results per call, list price per 1,000, price per 1,000 successful calls, and the clean text share.

## The Python harness: latency, schema parity and cost

`bench_latency.py` needs Python 3.9 or later and nothing else. Set the keys you hold and give it a file of queries, one per line:

```bash
export SPECSTREAM_API_KEY=...   # any of these can be left unset
export GOOGLE_CSE_KEY=... GOOGLE_CSE_CX=... EXA_API_KEY=... TAVILY_API_KEY=...
export FIRECRAWL_API_KEY=... BRAVE_API_KEY=... SERPAPI_KEY=...
python bench_latency.py queries.txt --runs 3
python bench_latency.py queries.txt --only google_cse,serpapi --parity
```

For each provider it prints calls, successful calls, error rate, p50 and p95 latency by nearest rank, mean results per call, **schema parity** (the share of successful replies in which the provider's own result reader found a title and a URL), the list price per 1,000 calls of the exact call sent, and the cost of this run's successful calls at that price. `out/latency.csv` holds one row per call and `out/summary.json` the summary. Keys that ride in the address (Google, SerpApi) are redacted before anything is printed or saved.

With `--parity` and `SPECSTREAM_API_KEY` set, each vendor's own request is also sent to SpecStream's drop-in route for it, and `summary.json` lists every reply field the vendor returned that the drop-in did not. Drop-in routes run the fast tier at $1 per 1,000.

| Provider | Vendor base | SpecStream drop-in base | Key goes in |
|---|---|---|---|
| Google Custom Search | `https://www.googleapis.com` | `https://api.specstream.ai` | `key=` |
| Exa | `https://api.exa.ai` | `https://api.specstream.ai/exa` | `x-api-key` |
| Tavily | `https://api.tavily.com` | `https://api.specstream.ai/tavily` | `Authorization: Bearer` |
| Firecrawl | `https://api.firecrawl.dev` | `https://api.specstream.ai/firecrawl` | `Authorization: Bearer` |
| SerpApi | `https://serpapi.com` | `https://api.specstream.ai/serpapi` | `api_key=` |
| Brave | `https://api.search.brave.com` | `https://api.specstream.ai` | `X-Subscription-Token` |

The full list of 78 drop-in routes, with where each key goes, is at [api.specstream.ai/v1/search-dialects](https://api.specstream.ai/v1/search-dialects).

## Migrations

Each file in [migrations/](migrations/) is the vendor's own call with one changed line, the base address, and reads the reply in the vendor's shape. Run any of them with your SpecStream key:

```bash
SPECSTREAM_API_KEY=... python migrations/tavily_to_specstream.py "EU AI Act general purpose model obligations"
```

* `google_cse_to_specstream.py`
* `exa_to_specstream.py`
* `tavily_to_specstream.py`
* `firecrawl_to_specstream.py` (search, and `--scrape <url>` for a page)
* `serpapi_to_specstream.py`
* `brave_to_specstream.py`

Moving off Google Custom Search before January 1, 2027:

* Find every call in a codebase: `pip install google-cse-migrator` then `google-cse-migrator .` ([PyPI](https://pypi.org/project/google-cse-migrator/)), or `npx @specstream/google-cse-migrator .` ([npm](https://www.npmjs.com/package/@specstream/google-cse-migrator))
* Paste your code, get it migrated: [specstream.ai/tools/google-cse-migrator](https://specstream.ai/tools/google-cse-migrator)

Put your own volumes into the [token tax calculator](https://specstream.ai/tools/token-tax-calculator). For a load test, $49 once buys 80,000 fast searches that never expire: [specstream.ai/deals](https://specstream.ai/deals).

## Tests

`python -m pytest -q` runs offline with canned replies in each vendor's documented shape: every script compiles, each migration sends its call to SpecStream with the key where the vendor puts it and reads the vendor's reply, each provider builds and parses its call, keys are redacted, and the summary math holds.

## Reading the extraction score

The score counts what each reply holds at the price in the table, so it reflects what the call you pay for returns. Here is the field the script reads as text for each provider:

| Provider | Results array | Text field read |
|---|---|---|
| SpecStream | `data.sources` | `snippet` |
| Exa | `results` | `text` or `highlights`, present only when `contents` is asked for |
| Tavily | `results` | `content` |
| Brave | `web.results` | `description` |
| Serper | `organic` | `snippet` |
| Parallel | `results` | `excerpts`, joined |
| Firecrawl | `data.web` | `markdown` when scraping is asked for, else `description` |

A SpecStream search reply carries more than a list of links. It reads the question, and for a question with one answer it returns `data.answer` with the `value` as the page prints it, the `page` it came from, and `seen_at`. For a request for many results it returns `data.rows`, each with `fields` for the facts asked, and every value has the page it was read from and its read time. Each source has `title`, `url`, `site`, `snippet`, and `published` or `modified` when the page states them.

To score SpecStream on longer text, add `-d passages=true` to the call: each source then gets up to 4 `highlights` from its page, about 1,900 characters, and the call takes up to about a second more. `-d compact=true` instead puts the best lines of the read page into each `snippet`, up to `source_max_chars` (4,000 by default). The price stays the same, because a call is charged by the results it returns. Change `items_jq` to read `highlights` if you use the first.

The Extract API returns `data.results[]` with `url`, `status`, `title`, `text` (the main text without menus, footers or ads, in Markdown by default), `published`, `modified`, `emails` and `read_from`, which says whether the text came from the live page, the site's own feed, or our dated copy.

## Send us your numbers

If you run the harness, I'd like to see the `summary.csv`, whatever it shows. Mail it to tarek@specstream.ai with the region you ran it from. SpecStream keys are made under Agents & API in the workspace at [specstream.ai/workspace/keys](https://specstream.ai/workspace/keys), and the full API reference is at [specstream.ai/agents.md](https://specstream.ai/agents.md).

API docs used for each call, read Dec 2, 2026: [SpecStream](https://specstream.ai/agents.md), [Exa search](https://exa.ai/docs/reference/search), [Tavily search](https://docs.tavily.com/documentation/api-reference/endpoint/search), [Brave web search](https://api-dashboard.search.brave.com/app/documentation/web-search/get-started), [Serper playground](https://serper.dev/playground), [Parallel search](https://docs.parallel.ai/api-reference/search-beta/search), [Firecrawl search](https://docs.firecrawl.dev/api-reference/endpoint/search).

## Related data and plans

* Side by side: [SerpApi alternative](https://specstream.ai/alternatives/serpapi), [Exa alternative](https://specstream.ai/alternatives/exa), [Tavily alternative](https://specstream.ai/alternatives/tavily), [Firecrawl alternative](https://specstream.ai/alternatives/firecrawl)
* Open samples with DOIs: [SpecStream tools](https://zenodo.org/records/23904369) and [Open Web Authority 100K](https://zenodo.org/records/24798026)
* API reference, quickstarts and the MCP server: [specstream.ai/docs](https://specstream.ai/docs)
* Every request ready to run in Postman: [SpecStream API collection](https://www.postman.com/specstream-9463290/specstream/collection/b1o0cmn/specstream-api)
* Ready datasets searched in plain words: [dataset finder](https://specstream.ai/tools/dataset-finder)
* Current offers: [specstream.ai/deals](https://specstream.ai/deals)
* Monthly plans: Starter $49, Growth $199 and Scale $499, each fee paid back as API credit; Enterprise from $2,500 a month. Every new account starts with $2 of credit, no card: [specstream.ai/pricing](https://specstream.ai/pricing)
