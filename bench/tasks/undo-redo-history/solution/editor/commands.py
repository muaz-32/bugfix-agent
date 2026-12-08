"""Edits that can be done and undone."""


class Insert:
    def __init__(self, pos: int, text: str):
        self.pos, self.text = pos, text

    def execute(self, doc) -> None:
        doc.insert(self.pos, self.text)

    def undo(self, doc) -> None:
        doc.delete(self.pos, len(self.text))


class Delete:
    def __init__(self, pos: int, n: int):
        self.pos, self.n = pos, n
        self.removed = ""

    def execute(self, doc) -> None:
        self.removed = doc.delete(self.pos, self.n)

    def undo(self, doc) -> None:
        doc.insert(self.pos, self.removed)


class ReplaceAll:
    def __init__(self, old: str, new: str):
        self.old, self.new = old, new
        self.count = 0
        self.before = ""

    def execute(self, doc) -> None:
        self.before = doc.text  # replacing back would also hit text that was already `new`
        self.count = doc.replace_all(self.old, self.new)

    def undo(self, doc) -> None:
        doc.text = self.before
