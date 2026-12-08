import pytest

from build.graph import CycleError, Graph, UnknownTarget
from build.runner import affected, build


def chain():
    g = Graph()
    g.add("fetch")
    g.add("compile", ["fetch"])
    g.add("test", ["compile"])
    return g


def test_chain_order():
    assert build(chain(), ["test"]) == ["fetch", "compile", "test"]


def test_actions_run():
    calls = []
    g = Graph()
    g.add("a", action=lambda: calls.append("a"))
    build(g, ["a"])
    build(g, ["a"], dry_run=True)
    assert calls == ["a"]


def test_cycle():
    g = Graph()
    g.add("a", ["b"])
    g.add("b", ["a"])
    with pytest.raises(CycleError) as err:
        build(g, ["a"])
    assert err.value.path == ["a", "b", "a"]


def test_unknown():
    with pytest.raises(UnknownTarget):
        build(chain(), ["deploy"])


def test_affected_chain():
    assert affected(chain(), "fetch") == ["fetch", "compile", "test"]
