# codechi:test zit
import os
import shutil
import subprocess

import pytest
from dan.paths.env_name import env_name


def _make_four(env):
    for name in ("gmake", "make"):
        path = shutil.which(name, path=env.get("PATH"))
        if path and subprocess.run([path, "--version"], env=env, capture_output=True).stdout.startswith(b"GNU Make 4."):
            return path
    pytest.skip("no GNU Make 4.x make was found on PATH")


@pytest.mark.parametrize("make_version", ["3.81", "4.x"])
@pytest.mark.parametrize("load_mode", ["single", "double"])
@pytest.mark.parametrize("caller_value", ["run $(DIR) now", "echo a # b"], ids=["dollar", "hash"])
def test_zone_mk_parses_and_preserves_team_command(root, make_version, load_mode, caller_value):
    env = os.environ.copy()
    for name in ("MAKEFILES", "MAKEFLAGS", "MFLAGS", "MAKELEVEL", env_name("CODETEAM_MANIFEST"),
                 "ZONE_MK_LOADED", "ZONE_TEST_ONE_TEAM_CMD"):
        env.pop(name, None)
    env["ZONE_TEST_ONE_CMD"] = caller_value
    if load_mode == "double":
        env["MAKEFILES"] = str(root / "zone/zone.mk")
    make = "/usr/bin/make" if make_version == "3.81" else _make_four(env)
    result = subprocess.run(
        [make, "-s", "-f", "zone/zone.mk", "-f", "-", "capture"],
        input=b"$(info CAPTURE<$(value ZONE_TEST_ONE_TEAM_CMD)>)\n.PHONY: capture\ncapture: ;\n",
        cwd=root, env=env, capture_output=True,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert result.stdout == b"CAPTURE<" + caller_value.encode() + b">\n"
