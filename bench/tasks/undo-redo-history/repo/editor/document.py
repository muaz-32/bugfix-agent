"""The text being edited."""


class Document:
    def __init__(self, text: str = ""):
        self.text = text

    def insert(self, pos: int, s: str) -> None:
        if not 0 <= pos <= len(self.text):
            raise IndexError(pos)
        self.text = self.text[:pos] + s + self.text[pos:]

    def delete(self, pos: int, n: int) -> str:
        if pos < 0 or n < 0 or pos + n > len(self.text):
            raise IndexError((pos, n))
        removed = self.text[pos:pos + n]
        self.text = self.text[:pos] + self.text[pos + n:]
        return removed

    def replace_all(self, old: str, new: str) -> int:
        if not old:
            raise ValueError("nothing to replace")
        count = self.text.count(old)
        self.text = self.text.replace(old, new)
        return count
