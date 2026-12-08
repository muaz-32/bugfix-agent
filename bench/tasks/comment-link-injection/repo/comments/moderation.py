"""Basic checks before a comment is accepted."""

MAX_LENGTH = 5000
BLOCKED_WORDS = {"spamword"}


class Rejected(ValueError):
    pass


def check(text: str) -> str:
    text = text.strip()
    if not text:
        raise Rejected("empty comment")
    if len(text) > MAX_LENGTH:
        raise Rejected("comment too long")
    if any(word in text.lower() for word in BLOCKED_WORDS):
        raise Rejected("blocked word")
    return text
