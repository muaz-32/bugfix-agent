from jobs.queue import JobQueue
from jobs.worker import Worker


def test_same_priority_is_fifo():
    q = JobQueue()
    for name in ["a", "b", "c"]:
        q.submit(name)
    assert Worker(q).drain() == ["a", "b", "c"]


def test_mixed_priorities():
    q = JobQueue()
    for name, priority in [("a", 1), ("b", 5), ("c", 1), ("d", 5)]:
        q.submit(name, priority)
    assert Worker(q).drain() == ["b", "d", "a", "c"]
