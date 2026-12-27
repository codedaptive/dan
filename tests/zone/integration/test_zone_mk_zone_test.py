# codechi:test zit
import os
import subprocess

import pytest
from dan.paths.env_name import env_name


@pytest.mark.parametrize("failing_dir, expected_failure", [
    pytest.param("pkg", True, id="first-fails"),
    pytest.param("", False, id="both-pass"),
])
def test_zone_mk_zone_test(root, tmp_path, failing_dir, expected_failure):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "Makefile").write_text(
        ".PHONY: test-one\ntest-one:\n"
        "\t@printf '%s\\n' '$(DIR)' >> dirs.log\n"
        f"\t@test '$(DIR)' != '{failing_dir}'\n"
    )
    zone_tool = tmp_path / "zone-tool"
    zone_tool.write_text('#!/bin/sh\nwhile [ "$1" != -- ]; do shift; done\nshift\nexec "$@"\n')
    zone_tool.chmod(0o755)
    env_tool = tmp_path / "env-tool"
    env_tool.write_text('#!/bin/sh\n[ "$1" = env-names ] || exit 2\nshift\n'
                        'sep=\nfor name do printf "%s%s=%s" "$sep" "$name" "$name"; '
                        'sep=" "; done\nprintf "\\n"\n')
    env_tool.chmod(0o755)
    env = {name: value for name, value in os.environ.items()
           if not name.startswith((env_name("CODETEAM_ZONE").removesuffix("ZONE"), "ZONE_", "MAKE"))
           and name != "MFLAGS"}
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_ENV_TOOL=str(env_tool))
    result = subprocess.run(["/usr/bin/make", "zone-test", "ZONE=pkg", f"ZONE_ROOT={repo}",
                             f"ZONE_TOOL={zone_tool}"], cwd=repo, env=env, capture_output=True, text=True)
    assert (repo / "dirs.log").read_text().splitlines() == ["pkg", "pkg/rust"]
    assert (result.returncode != 0) == expected_failure, result.stderr
