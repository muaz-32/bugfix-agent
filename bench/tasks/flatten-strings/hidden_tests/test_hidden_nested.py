from collections_util.nested import flatten, unique_flat


def test_strings_are_items():
    assert flatten(["a", ["b", ["c"]]]) == ["a", "b", "c"]
    assert unique_flat(["x", ["x", "y"]]) == ["x", "y"]


def test_dicts_are_items():
    assert flatten([{"k": 1}, [2]]) == [{"k": 1}, 2]
