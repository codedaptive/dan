import re

PROGRAM = re.compile(r"__main__|^(sys\.exit|raise SystemExit)", re.MULTILINE)
TEST_FUNCTION = re.compile(r"^(async )?def test_|^    def test_", re.MULTILINE)
_TOP_LEVEL_ASSERT = re.compile(r"^assert\b", re.MULTILINE)


def is_helper_module(path, *, ports) -> bool:
    try:
        text = ports.files.read_text(path, errors="replace")
    except OSError:
        return False
    return not (PROGRAM.search(text) or TEST_FUNCTION.search(text) or _TOP_LEVEL_ASSERT.search(text))
