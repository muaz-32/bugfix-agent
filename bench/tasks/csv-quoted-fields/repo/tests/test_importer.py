from contacts.importer import Contact, import_contacts


def test_simple_rows():
    text = "name,email,company\nAda,ada@example.com,Analytical\nBob, bob@example.com ,\n"
    assert import_contacts(text) == [
        Contact("Ada", "ada@example.com", "Analytical"),
        Contact("Bob", "bob@example.com", ""),
    ]


def test_empty():
    assert import_contacts("") == []
