# Update checker says 1.9.0 is newer than 1.10.0

Users on 1.10.0 keep getting told that 1.9.0 is an available update.
`is_newer("1.10.0", "1.9.0")` returns False, and `latest(["1.9.2", "1.10.0"])`
picks 1.9.2. Versions should compare number by number.
