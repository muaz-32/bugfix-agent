# Benchmark results

35 bugs (8 easy, 11 medium, 6 hard, 10 expert). A bug counts as **resolved** only if tests the agent never saw pass, and the project's original tests still pass.

| Model | Variant | Resolved | Easy | Medium | Hard | Expert | Said "fixed" but wasn't | Median steps | Median time | Median tokens / bug | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `groq/openai/gpt-oss-120b` | baseline | **34/35 (97%)** | 8/8 | 11/11 | 6/6 | 9/10 | 0 | 10 | 103s | 19,317 | free tier |

## Per task

| Task | Difficulty | Category | `groq/openai/gpt-oss-120b` baseline |
|---|---|---|---|
| leap-year | easy | dates | ✅ 9 steps |
| median-even | easy | math | ✅ 8 steps |
| pagination-last-page | easy | off-by-one | ✅ 9 steps |
| retry-attempts | easy | off-by-one | ✅ 8 steps |
| semver-compare | easy | comparison | ✅ 13 steps |
| slugify-edges | easy | strings | ✅ 9 steps |
| temperature-precision | easy | math | ✅ 9 steps |
| word-frequency | easy | strings | ✅ 10 steps |
| billing-summary-count | medium | python-gotcha | ✅ 8 steps |
| binary-search-bounds | medium | off-by-one | ✅ 10 steps |
| config-defaults-leak | medium | python-gotcha | ✅ 9 steps |
| csv-quoted-fields | medium | parsing | ✅ 13 steps |
| duration-format | medium | dates | ✅ 7 steps |
| flatten-strings | medium | recursion | ✅ 10 steps |
| interval-merge | medium | algorithms | ✅ 9 steps |
| query-plus-space | medium | web | ✅ 16 steps |
| roman-subtractive | medium | parsing | ✅ 10 steps |
| session-cleanup-crash | medium | python-gotcha | ✅ 9 steps |
| shared-default-tags | medium | python-gotcha | ✅ 7 steps |
| invoice-rounding | hard | numeric | ✅ 7 steps |
| job-queue-fifo | hard | ordering | ✅ 7 steps |
| lru-eviction | hard | caching | ✅ 10 steps |
| path-traversal | hard | security | ✅ 9 steps |
| payment-retry-swallow | hard | error-handling | ✅ 13 steps |
| stale-price-cache | hard | caching | ✅ 9 steps |
| build-diamond-deps | expert | graphs | ✅ 13 steps |
| comment-link-injection | expert | security | ✅ 19 steps |
| cursor-pagination-ties | expert | pagination | ✅ 14 steps |
| env-config-types | expert | config | ✅ 15 steps |
| inventory-drift | expert | state | ✅ 11 steps |
| multiline-log-parser | expert | parsing | ✅ 12 steps |
| sliding-window-limit | expert | algorithms | ✅ 13 steps |
| snapshot-replay | expert | off-by-one | ✅ 16 steps |
| undo-redo-history | expert | state | ✅ 14 steps |
| unicode-table-width | expert | unicode | ❌ 17 steps |

Regenerate with `bugfix-agent bench report`.
