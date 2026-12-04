from app.config import build_config


def test_defaults():
    assert build_config()["database"] == {"host": "localhost", "port": 5432}


def test_top_level_override():
    assert build_config({"debug": True})["debug"] is True


def test_nested_override():
    assert build_config({"database": {"host": "db"}})["database"] == {"host": "db", "port": 5432}
