"""Split lists into pages."""
from dataclasses import dataclass


@dataclass
class Page:
    items: list
    number: int
    total_pages: int

    @property
    def has_next(self) -> bool:
        return self.number < self.total_pages


def total_pages(count: int, per_page: int) -> int:
    if per_page <= 0:
        raise ValueError("per_page must be positive")
    return -(-count // per_page)


def paginate(items: list, page: int, per_page: int = 10) -> Page:
    pages = total_pages(len(items), per_page)
    if page < 1 or (pages and page > pages):
        raise ValueError(f"page {page} out of range")
    start = (page - 1) * per_page
    return Page(items[start:start + per_page], page, pages)
