# Token tax: how many tokens a web search puts in front of your model

An agent that calls a search API usually hands the whole reply to its model. Every token in that reply is paid for again as model input, and on most calls that costs more than the search itself. This folder measures that cost on the same questions across SpecStream, Exa and Tavily, and gives you the script to run it yourself.

Run of December 3, 2026: 20 questions from [SimpleQA Verified](https://huggingface.co/datasets/google/simpleqa-verified) (seeded draw, seed 20261203), 10 results a search, 15 call types, 300 calls, 0 failures. Full table, sources and the 20 questions: [results/2026-12-03.md](results/2026-12-03.md). Try your own volumes in the [token tax calculator](https://specstream.ai/tools/token-tax-calculator).

## Findings

**Search with page text in the reply.** This is the setting an agent uses when it wants to answer from the pages rather than from titles and links.

| Call | Mean o200k tokens a search | Against SpecStream compact | Gold answer in reply |
|---|---|---|---|
| SpecStream `/v1/web-search`, `speed=fast&compact=true` | 4,312 | 1x | 15/20 |
| Exa `/search`, `contents.text=true` | 56,230 | 13.0x | 19/20 |
| Tavily `/search`, `include_raw_content=true` | 73,624 | 17.1x | 16/20 |

Read by Claude Sonnet 5.5 at $2 per million input tokens, the total for 1,000 searches is:

| Call | Search price per 1,000 | Reader tokens per 1,000 | Total per 1,000 searches |
|---|---|---|---|
| SpecStream fast, compact | $1.00 | $8.62 | about $9.60 |
| Exa search with text | $7.00 | $112.46 | about $119 |
| Tavily basic with raw content | $8.00 | $147.25 | about $155 |

The reader cost is the mean o200k token count times $2 per million. Claude's own tokenizer was not run on this pass (`--claude` adds it), so treat these as estimates of the Claude bill. Search prices are list prices, and Exa's own replies in this run reported $0.007 billed for a search with text.

**Reading one page.** All six page calls read the same page, the top result of the SpecStream fast search.

| Call | Mean o200k tokens a page | Gold answer in reply |
|---|---|---|
| SpecStream `/v1/extract` with `query` set to the question (`max_chars` 4,000) | 1,074 | 11/20 |
| Exa `/contents`, `text=true` | 4,008 | 9/20 |
| Tavily `/extract` | 8,431 | 11/20 |
| Exa `/contents`, `highlights` with the question as `query` | 538 | 9/20 |
| Tavily `/extract` with the question as `query` (`chunks_per_source` 3) | 532 | 10/20 |
| SpecStream `/v1/extract`, whole page | 4,830 | 11/20 |

Against the full page reads of Exa `/contents` and Tavily `/extract`, SpecStream extract with the question sends 3.7x and 7.9x fewer tokens. Against Exa's and Tavily's own question focused reads, it sends about twice as many tokens, and carried the answer on 11 of 20 pages against 9 and 10. The two question focused Exa and Tavily calls ran about an hour after the rest, on the same pages.

## What the numbers do not say

Fewer tokens only helps if the answer is still in the reply, so every table here keeps the "Gold answer in reply" count: the questions whose answer string appears in the reply. Smaller search settings exist on each API too: Exa with highlights averaged 2,350 tokens and carried the answer on 19 of 20, and Tavily basic averaged 3,465 tokens with 16 of 20. Pick by both columns.

Latency in the table is wall time from one server, so it shows the order of the calls from that machine, not what you will see. SpecStream's published fast tier median is 937 ms over 6,548 live calls in the 7 days to December 1, 2026.

| Arm | Calls | Median o200k tokens | Mean o200k tokens | Median chars | Median ms | p90 ms | Gold answer in payload |
|---|---|---|---|---|---|---|---|
| ss_fast | 20 | 3,557 | 3,760 | 13,162 | 1213 | 1460 | 13/20 |
| ss_fast_compact | 20 | 4,044 | 4,312 | 16,454 | 2690 | 3197 | 15/20 |
| ss_fast_passages | 20 | 5,179 | 5,280 | 20,941 | 3973 | 4849 | 15/20 |
| ss_default | 20 | 5,659 | 5,569 | 21,006 | 3915 | 5129 | 18/20 |
| exa_search | 20 | 771 | 778 | 2,515 | 752 | 2132 | 6/20 |
| exa_search_text | 20 | 24,296 | 56,230 | 93,592 | 376 | 521 | 19/20 |
| exa_search_highlights | 20 | 2,160 | 2,350 | 7,420 | 422 | 2269 | 19/20 |
| tavily_search | 20 | 3,365 | 3,465 | 13,492 | 1948 | 3479 | 16/20 |
| tavily_search_raw | 20 | 53,655 | 73,624 | 191,906 | 1985 | 3305 | 16/20 |
| ss_extract | 20 | 2,378 | 4,830 | 9,122 | 1308 | 5540 | 11/20 |
| ss_extract_query | 20 | 1,086 | 1,074 | 4,254 | 1847 | 4436 | 11/20 |
| exa_contents | 20 | 2,077 | 4,008 | 7,912 | 206 | 496 | 9/20 |
| exa_contents_query | 20 | 469 | 538 | 1,765 | 224 | 398 | 9/20 |
| tavily_extract | 20 | 4,510 | 8,431 | 17,128 | 212 | 1232 | 11/20 |
| tavily_extract_query | 20 | 559 | 532 | 2,191 | 217 | 265 | 10/20 |

## Method

* Each question goes to every arm in the same order. The page arms read the top URL of the SpecStream fast search, so all six read the same page.
* A payload is the whole JSON body the API returned, serialized compactly. That is what an agent passes to its model when it forwards a tool result.
* Tokens are counted with `o200k_base` from tiktoken. Characters are counted too, and `--claude` adds Anthropic's free `count_tokens` on `claude-sonnet-5-5`.
* Gold answer matching is a normalized substring test (case, accents and punctuation folded).

## Run it

```bash
export SPECSTREAM_API_KEY=... EXA_API_KEY=... TAVILY_API_KEY=...
uv run --with tiktoken python3 -I token_tax_measure.py run --out ./runs/my-run
uv run --with tiktoken python3 -I token_tax_measure.py analyze --out ./runs/my-run
```

`run` resumes: a question and arm already saved is not called again. Raw replies, `per_call.json`, `summary.json` and `summary.md` land in the run folder. The script is the one used for the December 3 run; the only change is that it reads keys from these environment variables.

A SpecStream key comes with $2 of credit and no card at [specstream.ai](https://specstream.ai/signup). The search parameters used here (`speed`, `compact`, `passages`) are documented at [specstream.ai/docs/web-search](https://specstream.ai/docs/web-search).

## Accuracy, published separately

Token counts say nothing about whether the search found the right page. SpecStream's published accuracy figures, with method, are at [specstream.ai/benchmarks](https://specstream.ai/benchmarks): first on WideSearch at 64.0 item F1 (all 200 tasks, single trial; 57.32% Avg@4 on the official 4 trial protocol), 99 on SimpleQA Verified (100 question sample), and first on TRACE Extract v6 at 88.51% across 2,527 URLs.
