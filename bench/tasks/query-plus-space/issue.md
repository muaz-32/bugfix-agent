# Searching for "new york" finds nothing

Browsers submit forms as `?q=new+york`, but `parse_query` returns `new+york`.
In a query string `+` means a space (a real plus sign is sent as `%2B`).
