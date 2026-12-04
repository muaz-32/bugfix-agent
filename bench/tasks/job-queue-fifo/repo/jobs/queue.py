"""A small in-memory priority job queue."""
import itertools
from dataclasses import dataclass


@dataclass
class Job:
    name: str
    priority: int = 0
    seq: int = 0


class JobQueue:
    def __init__(self):
        self._jobs: list[Job] = []
        self._counter = itertools.count()

    def submit(self, name: str, priority: int = 0) -> Job:
        job = Job(name, priority, next(self._counter))
        self._jobs.append(job)
        return job

    def ordered(self) -> list[Job]:
        """Highest priority first."""
        return sorted(self._jobs, key=lambda j: (j.priority, j.seq), reverse=True)

    def pop(self) -> Job:
        job = self.ordered()[0]
        self._jobs.remove(job)
        return job

    def __len__(self) -> int:
        return len(self._jobs)
