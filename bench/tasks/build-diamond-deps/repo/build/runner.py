"""Run build actions in dependency order."""


def build(graph, targets, dry_run: bool = False) -> list[str]:
    ran = []
    for target in graph.order(targets):
        action = graph.action(target)
        if action is not None and not dry_run:
            action()
        ran.append(target)
    return ran


def affected(graph, changed: str) -> list[str]:
    """Targets to rebuild when `changed` changes, starting with itself."""
    return [changed] + graph.dependents(changed)
