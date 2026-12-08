"""Export every order by walking through the pages."""
from .paging import list_page


def iter_orders(orders, page_size: int = 20):
    cursor = None
    while True:
        page, cursor = list_page(orders, page_size, cursor)
        yield from page
        if cursor is None:
            return


def export_csv(orders, page_size: int = 20) -> str:
    lines = ["id,created_at,total"]
    lines += [f"{o.id},{o.created_at},{o.total / 100:.2f}" for o in iter_orders(orders, page_size)]
    return "\n".join(lines) + "\n"
