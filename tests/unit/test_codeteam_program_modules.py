"""Identify the share modules a program imports, including indirect imports."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_program_modules import program_modules


@pytest.mark.parametrize("files, program, expected", [
    ({"bin/prog": "import os\nimport codeteam_a\n    from codeteam_b import f\n",
      "share/codeteam_a.py": "from codeteam_c import g\n", "share/codeteam_b.py": "x = 1\n",
      "share/codeteam_c.py": "import codeteam_a\n"}, "bin/prog",
     {"bin/prog", "share/codeteam_a.py", "share/codeteam_b.py", "share/codeteam_c.py"}),
    ({"bin/prog": "import codeteam_gone\nimport codeteamish\n"}, "bin/prog", {"bin/prog"}),
    ({"bin/prog": "x = 'import codeteam_a'  # from codeteam_b import\n",
      "share/codeteam_a.py": "", "share/codeteam_b.py": ""}, "bin/prog", {"bin/prog"}),
    ({}, "bin/codeteam-buildq", set()),
], ids=["direct-indirect", "missing-module", "string-comment", "missing-program"])
def test_program_modules(tmp_path, files, program, expected):
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    assert program_modules(tmp_path, program) == expected
