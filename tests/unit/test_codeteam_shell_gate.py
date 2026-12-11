from pathlib import Path

import pytest

import codeteam_shell_gate as module

PLAIN = "#!/bin/bash\necho hello\n"
READS_GROUP = '#!/bin/bash\n[ "${CODETEAM_TEST_GROUP:-unit}" = integration ] || exit 0\n'


def script(tmp_path: Path, rel: str, text: str) -> Path:
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


@pytest.mark.parametrize("rel, text, group, expected", [
    ("pkg/tests/t.sh", PLAIN, "integration", "unit"),
    ("pkg/tests/t.sh", PLAIN, "unit", None),
    ("pkg/tests/t.sh", READS_GROUP, "unit", None),
    ("pkg/tests/t.sh", READS_GROUP, "integration", None),
    ("pkg/tests/t.sh", READS_GROUP, "validation", None),
    ("pkg/tests/integration/t.sh", PLAIN, "unit", "integration"),
    ("pkg/tests/integration/t.sh", PLAIN, "integration", None),
], ids=["plain-integration", "plain-unit", "reads-unit", "reads-integration", "reads-validation", "folder-unit", "folder-integration"])
def test_shell_skip_kind(tmp_path, rel, text, group, expected):
    assert module.shell_skip_kind(script(tmp_path, rel, text), rel, group) == expected
