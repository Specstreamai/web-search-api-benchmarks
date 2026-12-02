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
