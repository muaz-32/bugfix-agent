from app.config import DEFAULTS, build_config


def test_override_does_not_leak():
    build_config({"database": {"host": "db.internal"}})
    assert build_config()["database"]["host"] == "localhost"
    assert DEFAULTS["database"]["host"] == "localhost"


def test_configs_are_independent():
    first = build_config()
    first["cache"]["ttl"] = 1
    assert build_config()["cache"]["ttl"] == 300
