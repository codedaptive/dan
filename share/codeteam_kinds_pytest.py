"""codeteam_kinds_pytest: a pytest plugin that runs one test kind by name (rule 11; Bob's V55-25 item 1).

Load it with `-p codeteam_kinds_pytest` (share/ on PYTHONPATH) and name the kind with --codeteam-kind. Without the
option it does nothing. A test under a unit, integration or validation folder is that kind. An unnamed test is a
ZUT and runs only in the unit run, unless it is one that a unit run would not run: a test its own markers skip
under CODETEAM_TEST_GROUP=unit (a skipif or unittest.skipUnless gate), or one a unit run does not collect. Those
decide their own group, so the integration and validation runs keep them and their markers skip the rest.

Which unnamed tests a unit run would run is asked of pytest itself: a probe re-runs this collection with
--collect-only under CODETEAM_TEST_GROUP=unit and GROUP=unit, and this plugin, in probe mode, writes the nodeids it
collected and did not skip. A probe that writes nothing fails the run loudly; selecting without it would guess.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from codeteam_folder_kind import KINDS, folder_kind

KIND_OPTION = "--codeteam-kind"
PROBE_OPTION = "--codeteam-kind-probe"
PLUGIN = "codeteam_kinds_pytest"
PROBE_OUTPUT_LINES = 20


# The rest lives in sibling files, one symbol each, loaded by path; this module binds their names, so pytest still finds
# the two hooks by name on the one module it loads. Each piece reads this module's names through `host`, a live view of
# this namespace; the loader's own names are deleted afterwards, so they are not taken for this plugin's own.
_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("codeteam_jj_load_with_host", _here / "codeteam_jj_load_with_host.py")
_loader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_loader)
for _stem, _names in (
        ("pytest_addoption", "pytest_addoption"), ("pytest_collection_modifyitems", "pytest_collection_modifyitems"),
        ("write_unit_nodeids", "_write_unit_nodeids _skipped"), ("select", "_select"),
        ("probe_unit_run", "_probe_unit_run _probe_args")):
    _piece = _loader.codeteam_jj_load_with_host(_here / f"codeteam_kinds_pytest_{_stem}.py", globals())
    globals().update({_name: getattr(_piece, _name) for _name in _names.split()})
del importlib, _here, _spec, _loader, _stem, _names, _piece
