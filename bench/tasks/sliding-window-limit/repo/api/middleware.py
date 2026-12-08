"""Apply the rate limiter to incoming requests."""
import math
from dataclasses import dataclass, field


@dataclass
class Response:
    status: int
    headers: dict = field(default_factory=dict)
    body: str = ""


def handle(client_ip: str, limiter, app, now=None) -> Response:
    if not limiter.allow(client_ip, now):
        wait = math.ceil(limiter.retry_after(client_ip, now))
        return Response(429, {"Retry-After": str(wait)}, "Too many requests")
    return app()
