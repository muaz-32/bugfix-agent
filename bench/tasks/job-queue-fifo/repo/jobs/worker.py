"""Process queued jobs."""


class Worker:
    def __init__(self, queue, handler=None):
        self.queue = queue
        self.handler = handler or (lambda job: None)

    def drain(self) -> list[str]:
        done = []
        while len(self.queue):
            job = self.queue.pop()
            self.handler(job)
            done.append(job.name)
        return done
