"""Articles and a tiny in-memory library."""


class Article:
    def __init__(self, title: str, tags=None):
        self.title = title
        self.tags = list(tags) if tags else []

    def add_tag(self, tag: str) -> None:
        tag = tag.strip().lower()
        if tag and tag not in self.tags:
            self.tags.append(tag)

    def has_tag(self, tag: str) -> bool:
        return tag.strip().lower() in self.tags


class Library:
    def __init__(self):
        self.articles: list[Article] = []

    def publish(self, title: str, *tags: str) -> Article:
        article = Article(title)
        for tag in tags:
            article.add_tag(tag)
        self.articles.append(article)
        return article

    def tagged(self, tag: str) -> list[str]:
        return [a.title for a in self.articles if a.has_tag(tag)]
