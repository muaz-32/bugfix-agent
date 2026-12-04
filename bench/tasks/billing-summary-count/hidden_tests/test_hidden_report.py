from billing.report import summary


def test_count_and_average():
    assert summary(["a,10", "b,20"]) == {"total": 30.0, "count": 2, "average": 15.0}


def test_comments_not_counted():
    assert summary(["# export", "a,5", "", "b,10", "c,15"])["count"] == 3
