from blog.slugs import slugify, unique_slug


def test_punctuation_at_ends():
    assert slugify("Hello, World!") == "hello-world"


def test_surrounding_spaces_and_dashes():
    assert slugify("  Spaces  ") == "spaces"
    assert slugify("--Already--dashed--") == "already-dashed"


def test_unique_uses_clean_base():
    assert unique_slug("What's new?", {"what-s-new"}) == "what-s-new-2"
