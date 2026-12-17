# codechi:test zit
from types import SimpleNamespace
"""Identify imported share modules, including indirect imports and facade pieces."""

import pytest

from dan.integration.program_modules import program_modules


@pytest.mark.parametrize("files, program, expected", [
    ({"bin/prog": "import os\nimport codeteam_a\n    from codeteam_b import f\n",
      "share/codeteam_a.py": "from codeteam_c import g\n", "share/codeteam_b.py": "x = 1\n",
      "share/codeteam_c.py": "import codeteam_a\n"}, "bin/prog",
     {"bin/prog", "share/codeteam_a.py", "share/codeteam_b.py", "share/codeteam_c.py"}),
    ({"bin/prog": "import codeteam_gone\nimport codeteamish\n"}, "bin/prog", {"bin/prog"}),
    ({"bin/prog": "x = 'import codeteam_a'  # from codeteam_b import\n",
      "share/codeteam_a.py": "", "share/codeteam_b.py": ""}, "bin/prog", {"bin/prog"}),
    ({}, "bin/codeteam-buildq", set()),
    ({"bin/prog": "import codeteam_jj\n", "share/codeteam_jj.py": "",
      "share/codeteam_jj_a.py": "", "share/codeteam_jj_b.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_jj.py", "share/codeteam_jj_a.py", "share/codeteam_jj_b.py"}),
    ({"bin/prog": "import codeteam_hang\n", "share/codeteam_hang.py": "",
      "share/codeteam_hang_a.py": "", "share/codeteam_hang_b.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_hang.py", "share/codeteam_hang_a.py", "share/codeteam_hang_b.py"}),
    ({"bin/prog": "import codeteam_tm\n", "share/codeteam_tm.py": "",
      "share/codeteam_tm_a.py": "", "share/codeteam_tm_b.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_tm.py", "share/codeteam_tm_a.py", "share/codeteam_tm_b.py"}),
    ({"bin/prog": "import codeteam_launchd\n", "share/codeteam_launchd.py": "",
      "share/codeteam_launchd_a.py": "", "share/codeteam_launchd_b.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_launchd.py", "share/codeteam_launchd_a.py", "share/codeteam_launchd_b.py"}),
    ({"bin/prog": "import codeteam_kinds_pytest\n", "share/codeteam_kinds_pytest.py": "",
      "share/codeteam_kinds_pytest_a.py": "", "share/codeteam_kinds_pytest_b.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_kinds_pytest.py", "share/codeteam_kinds_pytest_a.py",
      "share/codeteam_kinds_pytest_b.py"}),
    ({"bin/prog": "import codeteam_jj\n", "share/codeteam_jj.py": "",
      "share/codeteam_jj_a.py": "import codeteam_other\n", "share/codeteam_jj_b.py": "",
      "share/codeteam_other.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_jj.py", "share/codeteam_jj_a.py", "share/codeteam_jj_b.py",
      "share/codeteam_other.py"}),
    ({"bin/prog": "import codeteam_tm\n", "share/codeteam_tm.py": "",
      "share/codeteam_tmux_terminal_start.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_tm.py"}),
    ({"bin/prog": "import codeteam_hang\n", "share/codeteam_hang.py": 'x = "codeteam_quoted_helper.py"\n',
      "share/codeteam_quoted_helper.py": ""}, "bin/prog",
     {"bin/prog", "share/codeteam_hang.py", "share/codeteam_quoted_helper.py"}),
    ({"bin/prog": "import codeteam_hang\n", "share/codeteam_hang.py": 'x = "codeteam_quoted_helper.py"\n'},
     "bin/prog", {"bin/prog", "share/codeteam_hang.py"}),
    ({"bin/prog": "from buildq import wiring as w", "bin/buildq/__init__.py": "",
      "bin/buildq/wiring.py": "import dan.runner.main", "lib/dan/__init__.py": "",
      "lib/dan/runner/__init__.py": "from . import config", "lib/dan/runner/config.py": "",
      "lib/dan/runner/main.py": "from .. import (model, helpers as h)\nfrom .local import x",
      "lib/dan/runner/local.py": "import buildq.wiring", "lib/dan/model/__init__.py": "",
      "lib/dan/helpers.py": "import codeteam_old", "share/codeteam_old.py": "",
      "lib/dan/unrelated.py": ""}, "bin/prog",
     {"bin/prog", "bin/buildq/__init__.py", "bin/buildq/wiring.py", "lib/dan/__init__.py",
      "lib/dan/runner/__init__.py", "lib/dan/runner/main.py", "lib/dan/runner/local.py",
      "lib/dan/runner/config.py", "lib/dan/model/__init__.py", "lib/dan/helpers.py", "share/codeteam_old.py"}),
    ({"bin/prog": '"""\nimport dan.real\n"""\nimport danish.a, buildqx.b\nfrom dan.p.missing import x',
      "lib/dan/real.py": "", "lib/dan/p/__init__.py": "", "bin/buildqx/b.py": "", "lib/danish/a.py": ""},
     "bin/prog", {"bin/prog", "lib/dan/real.py", "lib/dan/p/__init__.py"}),
], ids=["direct-indirect", "missing-module", "string-comment", "missing-program",
        "jj-pieces", "hang-pieces", "tm-pieces", "launchd-pieces", "kinds-pytest-pieces",
        "piece-import", "prefix-guard", "by-path-loader", "by-path-missing", "packages-and-relative-imports", "conservative-import-lines"])
def test_program_modules(shared_files, tmp_path, files, program, expected):
    for name, text in files.items():
        shared_files.ensure_folder((tmp_path / name).parent)
        shared_files.write_text((tmp_path / name), text)
    assert program_modules(tmp_path, program, ports=SimpleNamespace(files=shared_files)) == expected
