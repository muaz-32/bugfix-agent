from textui.report import customer_report, money
from textui.table import render
from textui.width import pad, truncate


def test_pad():
    assert pad("ab", 4) == "ab  "
    assert pad("ab", 4, "right") == "  ab"


def test_truncate():
    assert truncate("abcdefghij", 5) == "abcd…"
    assert truncate("abc", 5) == "abc"


def test_render_ascii():
    text = render(["Name", "City"], [["Ann", "Paris"], ["Bob", "Rome"]])
    assert text.splitlines() == [
        "Name | City ",
        "-----+------",
        "Ann  | Paris",
        "Bob  | Rome ",
    ]


def test_report():
    out = customer_report([{"name": "Ann", "city": "Oslo", "spend": 123456}])
    assert "1,234.56" in out
    assert money(5) == "0.05"
