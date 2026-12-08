"""Build targets and the dependencies between them."""
from __future__ import annotations

from collections import deque


class CycleError(Exception):
    def __init__(self, path):
        super().__init__(" -> ".join(path))
        self.path = path


class UnknownTarget(KeyError):
    pass


class Graph:
    def __init__(self):
        self._deps: dict[str, list[str]] = {}
        self._actions: dict[str, object] = {}

    def add(self, target: str, deps=(), action=None) -> None:
        self._deps[target] = list(deps)
        self._actions[target] = action

    def action(self, target: str):
        return self._actions[target]

    def order(self, targets) -> list[str]:
        """Every target needed to build `targets`, each after its dependencies."""
        result: list[str] = []
        visiting: set[str] = set()
        done: set[str] = set()

        def visit(target: str, path: list[str]) -> None:
            if target not in self._deps:
                raise UnknownTarget(target)
            if target in done:
                return
            if target in visiting:
                raise CycleError(path + [target])
            visiting.add(target)
            for dep in self._deps[target]:
                visit(dep, path + [target])
            visiting.discard(target)
            done.add(target)
            result.append(target)

        for target in targets:
            visit(target, [])
        return result

    def dependents(self, target: str) -> list[str]:
        """Every target that depends on `target`, directly or indirectly (nearest first)."""
        seen, found, queue = {target}, [], deque([target])
        while queue:
            current = queue.popleft()
            for other, deps in self._deps.items():
                if current in deps and other not in seen:
                    seen.add(other)
                    found.append(other)
                    queue.append(other)
        return found
