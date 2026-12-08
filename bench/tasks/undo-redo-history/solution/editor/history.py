"""Undo/redo stacks."""


class History:
    def __init__(self, doc):
        self.doc = doc
        self._undo: list = []
        self._redo: list = []

    def run(self, command) -> None:
        command.execute(self.doc)
        self._undo.append(command)
        self._redo.clear()  # a new edit starts a new branch: the undone edits can't be redone

    def undo(self) -> bool:
        if not self._undo:
            return False
        command = self._undo.pop()
        command.undo(self.doc)
        self._redo.append(command)
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        command = self._redo.pop()
        command.execute(self.doc)
        self._undo.append(command)
        return True
