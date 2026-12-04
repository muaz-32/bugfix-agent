from textstats.words import top_words, word_frequencies


def test_case_insensitive():
    assert word_frequencies("The cat and the hat")["the"] == 2


def test_punctuation_ignored():
    assert word_frequencies("Dog. dog, DOG!")["dog"] == 3
    assert top_words("Hello hello world.", 1) == ["hello"]


def test_contractions_kept():
    counts = word_frequencies("Don't stop, don't!")
    assert counts["don't"] == 2
