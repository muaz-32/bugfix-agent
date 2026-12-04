"""Store user files under a base folder."""
import os


class UnsafePath(Exception):
    pass


def safe_join(base: str, user_path: str) -> str:
    """Join user_path onto base, refusing anything that escapes base."""
    base = os.path.abspath(base)
    target = os.path.abspath(os.path.join(base, user_path))
    if os.path.commonpath([base, target]) != base:
        raise UnsafePath(user_path)
    return target


class Storage:
    def __init__(self, root: str):
        self.root = root

    def write(self, name: str, data: bytes) -> None:
        path = safe_join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def read(self, name: str) -> bytes:
        with open(safe_join(self.root, name), "rb") as f:
            return f.read()
