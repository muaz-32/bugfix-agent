from editor.commands import Delete, Insert, ReplaceAll
from editor.document import Document
from editor.history import History


def test_new_edit_clears_redo():
    doc = Document("hello")
    h = History(doc)
    h.run(Insert(5, " world"))
    h.undo()
    h.run(Insert(0, ">> "))
    assert h.redo() is False
    assert doc.text == ">> hello"


def test_undo_replace_all_is_exact():
    doc = Document("cat dog")
    h = History(doc)
    h.run(ReplaceAll("cat", "dog"))
    assert doc.text == "dog dog"
    h.undo()
    assert doc.text == "cat dog"
    h.redo()
    assert doc.text == "dog dog"


def test_mixed_session():
    doc = Document("one two")
    h = History(doc)
    h.run(ReplaceAll("one", "two"))
    h.run(Insert(0, "["))
    h.run(Delete(0, 1))
    for _ in range(3):
        h.undo()
    assert doc.text == "one two"
    h.redo()
    h.run(Insert(7, "!"))
    assert h.redo() is False
    assert doc.text == "two two!"
