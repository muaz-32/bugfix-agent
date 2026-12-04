from webkit.query import get_param, parse_query


def test_plus_is_space():
    assert get_param("q=new+york", "q") == "new york"
    assert get_param("name=J%C3%BCrgen+M", "name") == "Jürgen M"


def test_plus_in_key():
    assert parse_query("first+name=Ann") == {"first name": ["Ann"]}


def test_encoded_plus_stays_plus():
    assert get_param("tag=c%2B%2B", "tag") == "c++"
