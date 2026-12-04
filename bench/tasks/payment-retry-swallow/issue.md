# Orders get marked as paid when the payment provider is down

When every retry of `Gateway.charge` fails with a `ConnectionError`,
`charge()` quietly returns `None`, and `pay()` then marks the order "paid"
with no receipt. After the last attempt fails, the original error should be
raised so the order stays unpaid.
