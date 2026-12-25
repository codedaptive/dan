# codechi:test zit
import os
import subprocess

import pytest
from dan.paths.env_name import env_name


@pytest.mark.parametrize("makefiles, goal, repo_name, repo_output, make_args, failed_query, zone_exit", [
    pytest.param({}, "clean", "repo", "", (), False, 0, id="no-makefile"),
    pytest.param({}, "clean", "repo", "", (), False, 1, id="zone-clean-fails"),
    pytest.param({"Makefile": "clean:\n\t@echo repo-clean\n"},
                 "clean", "repo", "repo-clean", (), False, 0, id="repo-clean"),
    pytest.param({"Makefile": "all:\n\t@echo all\n"},
                 "clean", "repo", "", (), False, 0, id="repo-without-clean"),
    pytest.param({"Makefile": "distclean clean: \n\t@echo repo-clean\n"},
                 "clean", "repo", "repo-clean", (), False, 0, id="repo-multi-target"),
    pytest.param({"Makefile": "include rules.mk\nall:\n\t@echo all\n",
                  "rules.mk": "clean:\n\t@echo repo-clean\n"},
                 "clean", "repo", "repo-clean", (), False, 0, id="included-clean"),
    pytest.param({"Makefile": "include rules.mk\nall:\n\t@echo all\ndistclean: clean\n\t@echo distclean\n",
                  "rules.mk": "clean:\n\t@echo repo-clean\n"},
                 "distclean", "repo", "repo-clean", (), False, 0, id="included-clean-prerequisite"),
    pytest.param({"Makefile": "clean:\n\t@echo repo-clean\n"},
                 "clean", "my repo", "repo-clean", (), False, 0, id="repo-root-with-space"),
    pytest.param({"Makefile": "all:\n\t@echo all\nifeq ($(MAKECMDGOALS),clean)\n"
                  "clean:\n\t@echo repo-clean\nendif\n"},
                 "clean", "repo", "repo-clean", (), False, 0, id="goal-dependent-clean"),
    pytest.param({"Makefile": "all:\n\t@echo all\n"},
                 "clean", "repo", "", (), True, 0, id="failed-inner-query"),
    pytest.param({"Makefile": "test-one:\n\t@echo repo-test-one\n"},
                 "test-one", "my repo", "repo-test-one", ("DIR=x",), False, 0,
                 id="test-one-root-with-space"),
])
def test_zone_mk_clean(root, tmp_path, makefiles, goal, repo_name, repo_output, make_args, failed_query, zone_exit):
    repo = tmp_path / repo_name
    repo.mkdir()
    for name, content in makefiles.items():
        (repo / name).write_text(content)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    zone_tool = bin_dir / "zone-tool"
    zone_tool.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "$TEST_ZONE_LOG"\nexit {zone_exit}\n')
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
    if failed_query:
        inner_make = tmp_path / "failing-make"
        inner_make.write_text("#!/bin/sh\nexit 2\n")
        inner_make.chmod(0o755)
        make_args = (*make_args, f"MAKE={inner_make}")
    result = subprocess.run(["/usr/bin/make", goal, f"ZONE_ROOT={repo}", f"ZONE_TOOL={zone_tool}",
                             *make_args], cwd=repo, env=env, capture_output=True, text=True)
    assert (result.returncode != 0) == (failed_query or zone_exit != 0), result.stderr
    assert "overriding recipe" not in result.stderr
    assert "ignoring old recipe" not in result.stderr
    assert "overriding commands" not in result.stderr
    assert "ignoring old commands" not in result.stderr
    assert not ccting_log.exists()
    if failed_query:
        assert any("warning" in line.lower() for line in result.stderr.splitlines())
        assert not zone_log.exists()
    elif repo_output:
        assert repo_output in result.stdout
        assert not zone_log.exists()
    else:
        assert zone_log.exists()
        assert zone_log.read_text() == f"clean {repo}\n"
