# Environment variable overrides are broken

Setting `APP_DEBUG=false` turns debug mode ON. And `APP_DB__PORT=6543` makes
startup fail with "db.port must be an int", even though `APP_WORKERS=8` works
fine. Boolean settings should accept the usual spellings (true/false, 1/0,
yes/no, on/off, in any case); any other value should be rejected with an error
at startup instead of guessing.
