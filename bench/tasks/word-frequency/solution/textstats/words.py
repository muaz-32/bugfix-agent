"""Word statistics for blog posts."""
import re
from collections import Counter


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower())


def word_frequencies(text: str) -> Counter:
    return Counter(words(text))


def top_words(text: str, n: int = 3) -> list[str]:
    return [word for word, _ in word_frequencies(text).most_common(n)]
