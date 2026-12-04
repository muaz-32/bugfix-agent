from contacts.importer import Contact, import_contacts


def test_quoted_commas():
    text = 'name,email,company\n"Doe, Jane",jane@example.com,"Acme, Inc."\n'
    assert import_contacts(text) == [Contact("Doe, Jane", "jane@example.com", "Acme, Inc.")]


def test_escaped_quotes():
    text = 'name,email,company\nSam,sam@example.com,"The ""Best"" Co"\n'
    assert import_contacts(text)[0].company == 'The "Best" Co'
