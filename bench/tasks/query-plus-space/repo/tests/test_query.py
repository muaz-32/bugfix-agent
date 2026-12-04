from webkit.query import get_param, parse_query


def test_multiple_values():
    assert parse_query("?a=1&b=2&a=3") == {"a": ["1", "3"], "b": ["2"]}


def test_percent_encoding():
    assert get_param("q=new%20york", "q") == "new york"


def test_default():
    assert get_param("a=1", "b", "x") == "x"
