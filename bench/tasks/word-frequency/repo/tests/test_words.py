from textstats.words import top_words, word_frequencies


def test_counts():
    assert word_frequencies("a b a")["a"] == 2


def test_top_words():
    assert top_words("x y x z x y", 2) == ["x", "y"]
