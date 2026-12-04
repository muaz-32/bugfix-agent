from releases.versions import is_newer, latest


def test_double_digit_minor():
    assert is_newer("1.10.0", "1.9.0")
    assert not is_newer("1.9.0", "1.10.0")


def test_double_digit_major():
    assert not is_newer("2.0.0", "10.0.0")


def test_latest_double_digit():
    assert latest(["1.9.2", "1.10.0", "1.2.0"]) == "1.10.0"
