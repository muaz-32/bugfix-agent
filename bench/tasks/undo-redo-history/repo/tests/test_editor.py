from editor.commands import Delete, Insert, ReplaceAll
from editor.document import Document
from editor.history import History


def test_insert_undo_redo():
    doc = Document("hello")
    h = History(doc)
    h.run(Insert(5, " world"))
    assert doc.text == "hello world"
    assert h.undo() and doc.text == "hello"
    assert h.redo() and doc.text == "hello world"


def test_delete_undo():
    doc = Document("hello world")
    h = History(doc)
    h.run(Delete(5, 6))
    assert doc.text == "hello"
    h.undo()
    assert doc.text == "hello world"


def test_replace_all_undo():
    doc = Document("cat and bird")
    h = History(doc)
    h.run(ReplaceAll("cat", "dog"))
    assert doc.text == "dog and bird"
    h.undo()
    assert doc.text == "cat and bird"


def test_nothing_to_undo():
    assert History(Document()).undo() is False
