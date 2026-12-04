# Users can read files from a sibling folder

Uploads are stored in `/srv/uploads`. Requesting `../uploads-private/report.pdf`
passes the safety check, because `/srv/uploads-private/...` starts with the
text `/srv/uploads`. Any path that ends up outside the base folder must be
rejected with `UnsafePath`.
