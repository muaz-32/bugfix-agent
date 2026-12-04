from jobs.queue import JobQueue
from jobs.worker import Worker


def test_high_priority_first():
    q = JobQueue()
    q.submit("low", priority=1)
    q.submit("high", priority=5)
    assert Worker(q).drain() == ["high", "low"]


def test_empty():
    assert Worker(JobQueue()).drain() == []


def test_handler_called():
    seen = []
    q = JobQueue()
    q.submit("a")
    Worker(q, seen.append).drain()
    assert [j.name for j in seen] == ["a"]
