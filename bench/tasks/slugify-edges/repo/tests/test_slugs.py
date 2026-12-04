from blog.slugs import slugify, unique_slug


def test_basic():
    assert slugify("hello world") == "hello-world"
    assert slugify("Python 3 tips") == "python-3-tips"


def test_unique():
    assert unique_slug("a b", {"a-b"}) == "a-b-2"
    assert unique_slug("a b", {"a-b", "a-b-2"}) == "a-b-3"
