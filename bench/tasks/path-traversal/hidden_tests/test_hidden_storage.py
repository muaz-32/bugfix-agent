import pytest

from files.storage import Storage, UnsafePath, safe_join


def test_sibling_with_same_prefix():
    with pytest.raises(UnsafePath):
        safe_join("/srv/uploads", "../uploads-private/report.pdf")


def test_storage_sibling(tmp_path):
    (tmp_path / "data2").mkdir()
    (tmp_path / "data2" / "secret.txt").write_bytes(b"secret")
    store = Storage(str(tmp_path / "data"))
    with pytest.raises(UnsafePath):
        store.read("../data2/secret.txt")


def test_base_itself_and_inside_still_allowed():
    assert safe_join("/srv/uploads", ".") == "/srv/uploads"
    assert safe_join("/srv/uploads", "x/../y.txt") == "/srv/uploads/y.txt"
