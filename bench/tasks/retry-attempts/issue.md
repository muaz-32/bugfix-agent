# retry(fetch, attempts=3) only tries twice

A flaky call that succeeds on its third try still raises `RetryError`, and the
logs show only two attempts. With `attempts=1` the function isn't called at all.
