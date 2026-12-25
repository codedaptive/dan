from fnmatch import fnmatchcase


def is_test_name(name: str) -> bool:
    last = name.rsplit("/", 1)[-1]
    return fnmatchcase(last, "test_*.py") or fnmatchcase(last, "*_test.py")
