# Config overrides leak between app instances

After building one app with a custom database host, every later
`build_config()` call also gets that host instead of "localhost". It looks
like the defaults themselves are being modified.
