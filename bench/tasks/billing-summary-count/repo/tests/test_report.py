from billing.report import Row, parse, summary, top_customer


def test_parse_skips_comments():
    assert list(parse(["# header", "acme, 10", ""])) == [Row("acme", 10.0)]


def test_empty_summary():
    assert summary([]) == {"total": 0, "count": 0, "average": 0.0}


def test_top_customer():
    assert top_customer(["a,10", "b,5", "b,7"]) == "b"
