from cache.lru import LRUCache
from cache.memo import memoize


def test_get_counts_as_use():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.get("a")
    c.put("c", 3)
    assert "a" in c
    assert "b" not in c


def test_memoize_keeps_hot_values():
    calls = []

    @memoize(capacity=2)
    def double(x):
        calls.append(x)
        return 2 * x

    for x in [1, 2, 1, 3, 1]:
        double(x)
    assert calls == [1, 2, 3]
