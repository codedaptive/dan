# codechi:test zit
import os
import subprocess

import pytest
from dan.paths.env_name import env_name


@pytest.mark.parametrize("makefile, repo_clean", [
    pytest.param(None, False, id="no-makefile"),
    pytest.param("clean:\n\t@echo repo-clean\n", True, id="repo-clean"),
    pytest.param("all:\n\t@echo all\n", False, id="repo-without-clean"),
    pytest.param("distclean clean: \n\t@echo repo-clean\n", True, id="repo-multi-target"),
])
def test_zone_mk_clean(root, tmp_path, makefile, repo_clean):
    repo = tmp_path / "repo"
    repo.mkdir()
    if makefile is not None:
        (repo / "Makefile").write_text(makefile)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    zone_tool = bin_dir / "zone-tool"
    zone_tool.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$TEST_ZONE_LOG"\n')
    zone_tool.chmod(0o755)
    ccting = bin_dir / "ccting"
    ccting.write_text('#!/bin/sh\nprintf "called\\n" >> "$TEST_CCTING_LOG"\n')
    ccting.chmod(0o755)
    env_tool = bin_dir / "env-tool"
    env_tool.write_text('#!/bin/sh\n[ "$1" = env-names ] || exit 2\nshift\n'
                        'sep=\nfor name do printf "%s%s=%s" "$sep" "$name" "$name"; '
                        'sep=" "; done\nprintf "\\n"\n')
    env_tool.chmod(0o755)
    zone_log = tmp_path / "zone.log"
    ccting_log = tmp_path / "ccting.log"
    env = {name: value for name, value in os.environ.items()
           if not name.startswith((env_name("CODETEAM_ZONE").removesuffix("ZONE"), "ZONE_", "MAKE"))
           and name != "MFLAGS"}
    env.update(MAKEFILES=str(root / "zone/zone.mk"), ZONE_ENV_TOOL=str(env_tool),
               PATH=f'{bin_dir}{os.pathsep}{env.get("PATH", "")}',
               TEST_ZONE_LOG=str(zone_log), TEST_CCTING_LOG=str(ccting_log))
    result = subprocess.run(["/usr/bin/make", "clean", f"ZONE_ROOT={repo}", f"ZONE_TOOL={zone_tool}"],
                            cwd=repo, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "overriding recipe" not in result.stderr
    assert "ignoring old recipe" not in result.stderr
    assert not ccting_log.exists()
    if repo_clean:
        assert "repo-clean" in result.stdout
        assert not zone_log.exists()
    else:
        assert zone_log.exists()
        assert zone_log.read_text() == f"clean {repo}\n"
