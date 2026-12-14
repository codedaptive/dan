"""Whether a file name is a pytest file by name: test_*.py or *_test.py."""


def _is_py_test(name):
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))
