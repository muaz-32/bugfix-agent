import pytest

from files.storage import Storage, UnsafePath, safe_join


def test_join_inside():
    assert safe_join("/srv/uploads", "a/b.txt") == "/srv/uploads/a/b.txt"


def test_parent_escape():
    with pytest.raises(UnsafePath):
        safe_join("/srv/uploads", "../etc/passwd")


def test_absolute_path():
    with pytest.raises(UnsafePath):
        safe_join("/srv/uploads", "/etc/passwd")


def test_round_trip(tmp_path):
    store = Storage(str(tmp_path / "data"))
    store.write("notes/a.txt", b"hi")
    assert store.read("notes/a.txt") == b"hi"
