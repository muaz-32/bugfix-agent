# Invoices are sometimes a cent short

Finance rounds money half-up to whole cents, like on paper: a line of $1.005
should be $1.01, and 1.25% tax on $10.00 should be $0.13. Our invoices show
$1.00 and $0.12. Line amounts, tax and totals should all round half-up to
cents. Amounts should stay plain numbers (floats) for the rest of the app.
