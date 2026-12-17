# codechi:test zut
import pytest

from dan.review.attribution import step_zone


@pytest.mark.parametrize("name, expected", [
    ("compile Core (src/core)", "Core"),
    ("tests B (src/b)", "owner of tests B (src/b)"),
    ("type check", None),
    ("compile", None),
    ("repo gates", None),
], ids=["compile", "test", "type-check", "compile-without-zone", "repo-gates"])
def test_step_zone(name, expected):
    def is_test_step(value):
        return value.startswith(("tests ", "rits "))

    assert step_zone(name, is_test_step, lambda value: "owner of " + value if name == "tests B (src/b)" else "never") == expected
