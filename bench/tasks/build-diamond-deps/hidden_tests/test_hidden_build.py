import pytest

from build.graph import CycleError, Graph
from build.runner import affected, build


def project(calls=None):
    g = Graph()
    act = (lambda name: (lambda: calls.append(name))) if calls is not None else (lambda name: None)
    g.add("codegen", action=act("codegen"))
    g.add("compile", ["codegen"], action=act("compile"))
    g.add("lint", ["codegen"], action=act("lint"))
    g.add("test", ["compile", "lint"], action=act("test"))
    g.add("package", ["compile", "codegen"], action=act("package"))
    return g


def check_order(g, order):
    assert len(order) == len(set(order)), order
    for target in order:
        for dep in g._deps[target]:
            assert order.index(dep) < order.index(target), (dep, target)


def test_each_target_once():
    calls = []
    g = project(calls)
    order = build(g, ["test", "package"])
    check_order(g, order)
    assert set(order) == {"codegen", "compile", "lint", "test", "package"}
    assert sorted(calls) == sorted(order)


def test_same_target_twice():
    assert build(project(), ["compile", "compile"]) == ["codegen", "compile"]


def test_affected_no_duplicates():
    out = affected(project(), "codegen")
    assert out[0] == "codegen"
    assert len(out) == len(set(out))
    assert set(out) == {"codegen", "compile", "lint", "test", "package"}


def test_cycle_still_detected():
    g = project()
    g.add("codegen", ["test"])
    with pytest.raises(CycleError):
        build(g, ["package"])
