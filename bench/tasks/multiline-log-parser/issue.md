# The error dashboard over-counts and misses servers

The dashboard is built from our log parser and it's wrong in two ways:

- One exception with a 10-line traceback shows up as 11 entries, 10 of them
  "UNKNOWN". A traceback should stay part of the log entry it belongs to.
- Logs from our new servers aren't recognised at all. Their timestamps end in
  "Z" (UTC), like `2026-03-01T10:00:06Z`, instead of an offset like `+00:00`.
