from cms.articles import Article, Library


def test_untagged_articles_are_independent():
    first, second = Article("first"), Article("second")
    first.add_tag("python")
    assert second.tags == []


def test_library_tags_stay_separate():
    lib = Library()
    lib.publish("A", "python")
    lib.publish("B", "rust")
    assert lib.tagged("python") == ["A"]
    assert lib.tagged("rust") == ["B"]
