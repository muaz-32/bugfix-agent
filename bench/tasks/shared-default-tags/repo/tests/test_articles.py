from cms.articles import Article, Library


def test_initial_tags():
    assert Article("x", ["a"]).tags == ["a"]


def test_add_tag_normalizes():
    article = Article("x", [])
    article.add_tag("  Python ")
    article.add_tag("python")
    assert article.tags == ["python"]


def test_library_single_article():
    lib = Library()
    lib.publish("Intro", "Python")
    assert lib.tagged("python") == ["Intro"]
