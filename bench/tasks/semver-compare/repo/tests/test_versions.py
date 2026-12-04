from releases.versions import is_newer, latest


def test_patch_bump_is_newer():
    assert is_newer("1.2.4", "1.2.3")


def test_major_bump_with_prefix():
    assert is_newer("v2.0.0", "1.9.9")


def test_same_version_is_not_newer():
    assert not is_newer("1.2.3", "1.2.3")


def test_latest():
    assert latest(["1.0.0", "1.2.0", "1.1.0"]) == "1.2.0"
