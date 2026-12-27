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


@pytest.mark.parametrize("mapped, values, expression, expected", [
    pytest.param(True, {"MAPPED_ZONE": "lane-z"}, "ZONE", "lane-z", id="mapped-zone"),
    pytest.param(True, {"MAPPED_TEST_GROUP": "integration"}, "ZONE_TEST_RUN_GROUP", "integration", id="mapped-group"),
    pytest.param(True, {"MAPPED_OWNS": "pkg/a pkg/b"}, "ZONE_TEST_ONE_KEY",
                 "one pkg/example owns=pkg/a pkg/b", id="mapped-owns"),
    pytest.param(False, {env_name("CODETEAM_OWNS"): "pkg/a pkg/b"}, "ZONE_TEST_ONE_KEY",
                 "one pkg/example owns=pkg/a pkg/b", id="identity-key"),
    pytest.param(True, {"MAPPED_KINDS_BY_NAME": "1"}, "ZONE_TEST_KINDS_WORD",
                 "env:MAPPED_KINDS_BY_NAME=1", id="mapped-kinds"),
    pytest.param(True, {"MAPPED_RIT_SELECTOR": "sel"}, "ZONE_TEST_RIT_WORD",
                 "env:MAPPED_RIT_SELECTOR=sel", id="mapped-rit"),
    pytest.param(True, {"MAPPED_MANIFEST": "/tmp/m.toml"}, "call zone_env,CODETEAM_MANIFEST",
                 "/tmp/m.toml", id="mapped-manifest"),
    pytest.param(False, {env_name("CODETEAM_CLEAN_NO_WAIT"): "1"}, "call zone_env,CODETEAM_CLEAN_NO_WAIT",
                 "1", id="real-clean-no-wait"),
    pytest.param(True, {"MAPPED_KINDS_BY_NAME": "1"}, None,
                 "MAPPED_TEST_GROUP=integration", id="mapped-group-recipe"),
])
def test_zone_mk_env_names(root, tmp_path, mapped, values, expression, expected):
    env = {name: value for name, value in os.environ.items()
           if not name.startswith((env_name("CODETEAM_ZONE").removesuffix("ZONE"), "MAPPED_", "ZONE_", "MAKE"))
           and name not in ("MFLAGS", "GROUP", "PYTEST_ARGS", "PYTEST_ADDOPTS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")}
    env.update(values)
    if mapped:
        stub = tmp_path / "env-tool"
        stub.write_text('#!/bin/sh\n[ "$1" = env-names ] || exit 2\nshift\n'
                        'sep=\nfor name do printf "%s%s=MAPPED_%s" "$sep" "$name" "${name#CODETEAM_}"; '
                        'sep=" "; done\nprintf "\\n"\n')
        stub.chmod(0o755)
        env["ZONE_ENV_TOOL"] = str(stub)
    if expression is None:
        env["ZONE_TEST_ONE_CMD"] = "echo run"
        result = subprocess.run(
            ["/usr/bin/make", "-n", "-f", "zone/zone.mk", "zone-test-one", "ZONE_ROOT_MAKEFILE=",
             "ZONE_TEST_ONE_KEY=key", "DIR=tests/zone/integration/test_zone_mk_parses.py"],
            cwd=root, env=env, capture_output=True,
        )
    else:
        result = subprocess.run(
            ["/usr/bin/make", "-s", "-f", "zone/zone.mk", "-f", "-", "capture",
             "DIR=pkg/example", "ZONE_ROOT_MAKEFILE="],
            input=f"$(info CAPTURE<$({expression})>)\n.PHONY: capture\ncapture: ;\n".encode(),
            cwd=root, env=env, capture_output=True,
        )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    if expression is None:
        assert expected.encode() in result.stdout.split()
    else:
        assert result.stdout == f"CAPTURE<{expected}>\n".encode()
