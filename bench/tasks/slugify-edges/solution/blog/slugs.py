"""Turn post titles into URL slugs."""
import re


def slugify(title: str) -> str:
    """'Hello World' -> 'hello-world'"""
    slug = title.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")


def unique_slug(title: str, existing: set[str]) -> str:
    base = slugify(title)
    slug, n = base, 2
    while slug in existing:
        slug = f"{base}-{n}"
        n += 1
    return slug
