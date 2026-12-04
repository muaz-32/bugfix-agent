# Contacts with commas in their name are imported wrong

Importing a CSV exported from Excel garbles any field that contains a comma.
A row like `"Doe, Jane",jane@example.com,"Acme, Inc."` ends up with the name
`"Doe` and the email ` Jane"`. Quoted fields (including doubled quotes inside
them, like `"The ""Best"" Co"`) should be read the way any CSV reader does.
