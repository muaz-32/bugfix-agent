# Nightly session cleanup crashes

The cleanup job fails with `RuntimeError: dictionary changed size during
iteration` whenever there are expired sessions, so expired sessions pile up.
`cleanup()` should remove every expired session and return how many it removed.
