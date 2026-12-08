from textui.report import customer_report
from textui.table import render
from textui.width import display_width, pad, truncate

JOSE = "Jose\u0301"  # "José" typed with a combining accent


def test_display_width():
    assert display_width("abc") == 3
    assert display_width(JOSE) == 4
    assert display_width("東京") == 4
    assert display_width("😀") == 2


def test_pad_wide_and_combining():
    assert pad("東京", 6) == "東京  "
    assert pad(JOSE, 6, "right") == "  " + JOSE


def test_truncate_wide():
    out = truncate("東京都庁舎ビル", 9)  # 14 columns
    assert display_width(out) <= 9
    assert out.endswith("…") and out.startswith("東京都")
    assert truncate("東京", 9) == "東京"


def test_table_lines_up():
    text = render(["Name", "City"], [[JOSE, "東京"], ["Ann", "Paris"], ["山田太郎", "Ōsaka"]])
    assert len({display_width(line) for line in text.splitlines()}) == 1


def test_long_names_respect_limit():
    out = customer_report([{"name": "山田太郎山田太郎山田太郎山田太郎", "city": "Kyoto", "spend": 100}])
    widths = {display_width(line) for line in out.splitlines()}
    assert len(widths) == 1
    assert max(widths) <= 24 + 3 + 5 + 3 + 5
