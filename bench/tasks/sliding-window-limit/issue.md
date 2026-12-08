# Clients can make twice the allowed requests

With a limit of 5 requests per 60 seconds, a client can send 5 requests at
12:00:59 and 5 more at 12:01:01, and all 10 succeed. The limit is meant to
apply to *any* 60-second period, as the class docstring says. Also, the
`Retry-After` header we send with 429 responses should say how long until a
request will actually be allowed again.
