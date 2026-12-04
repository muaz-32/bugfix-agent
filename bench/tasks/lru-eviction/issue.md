# Our LRU cache evicts the most popular entries

With capacity 2: `put("a")`, `put("b")`, `get("a")`, `put("c")` evicts "a"
even though it was just used, and keeps "b". Reading a key should count as
using it. Because of this, `@memoize` keeps recomputing our hottest results.
