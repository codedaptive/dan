import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("codeteam_shell_gate", ROOT / "share" / "codeteam_shell_gate.py")
module = importlib.util.module_from_spec(spec)
dont_write_bytecode = sys.dont_write_bytecode
sys.path.insert(0, str(ROOT / "share"))
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = dont_write_bytecode
    sys.path.pop(0)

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
