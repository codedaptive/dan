# codechi:test zit
import json
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest
from dan.adapters.files import LocalFiles
from dan.paths.env_name import env_name


@pytest.mark.parametrize("makefiles, goal, repo_name, repo_output, make_args, failed_query, zone_exit, zone_verb", [
    pytest.param({}, "clean", "repo", "", (), False, 0, "clean", id="no-makefile"),
    pytest.param({}, "clean", "repo", "", (), False, 1, "clean", id="zone-clean-fails"),
    pytest.param({}, "tingclean", "repo", "", (), False, 0, "tingclean", id="tingclean-no-makefile"),
    pytest.param({"Makefile": "tingclean:\n\t@echo repo-tingclean\n"},
                 "tingclean", "repo", "repo-tingclean", (), False, 0, None, id="repo-tingclean"),
    pytest.param({"Makefile": "clean:\n\t@echo repo-clean\n"},
                 "clean", "repo", "repo-clean", (), False, 0, None, id="repo-clean"),
    pytest.param({"Makefile": "all:\n\t@echo all\n"},
                 "clean", "repo", "", (), False, 0, "clean", id="repo-without-clean"),
    pytest.param({"Makefile": "distclean clean: \n\t@echo repo-clean\n"},
                 "clean", "repo", "repo-clean", (), False, 0, None, id="repo-multi-target"),
    pytest.param({"Makefile": "include rules.mk\nall:\n\t@echo all\n",
                  "rules.mk": "clean:\n\t@echo repo-clean\n"},
                 "clean", "repo", "repo-clean", (), False, 0, None, id="included-clean"),
    pytest.param({"Makefile": "include rules.mk\nall:\n\t@echo all\ndistclean: clean\n\t@echo distclean\n",
                  "rules.mk": "clean:\n\t@echo repo-clean\n"},
                 "distclean", "repo", "repo-clean", (), False, 0, None, id="included-clean-prerequisite"),
    pytest.param({"Makefile": "clean:\n\t@echo repo-clean\n"},
                 "clean", "my repo", "repo-clean", (), False, 0, None, id="repo-root-with-space"),
    pytest.param({"Makefile": "all:\n\t@echo all\nifeq ($(MAKECMDGOALS),clean)\n"
                  "clean:\n\t@echo repo-clean\nendif\n"},
                 "clean", "repo", "repo-clean", (), False, 0, None, id="goal-dependent-clean"),
    pytest.param({"Makefile": "all:\n\t@echo all\n"},
                 "clean", "repo", "", (), True, 0, None, id="failed-inner-query"),
    pytest.param({"Makefile": "test-one:\n\t@echo repo-test-one\n"},
                 "test-one", "my repo", "repo-test-one", ("DIR=x",), False, 0, None,
                 id="test-one-root-with-space"),
])
def test_zone_mk_clean(root, tmp_path, makefiles, goal, repo_name, repo_output, make_args, failed_query, zone_exit,
                       zone_verb):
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
        assert zone_log.read_text() == f"{zone_verb} {repo}\n"


@pytest.mark.parametrize("record, held, wait", [
    pytest.param({"kind": "zone", "zone": "z"}, True, False, id="held-zit-lock"),
    pytest.param({"kind": "zone"}, False, False, id="zone-without-zone"),
    pytest.param({"kind": "zone", "zone": "z"}, True, True, id="manifest-deadline"),
])
def test_zone_mk_clean_refuses_held_zit_lock(root, tmp_path, record, held, wait):
    main = (tmp_path / "main").resolve()
    worktree = (tmp_path / "worktree").resolve()
    main.mkdir()
    env = {name: value for name, value in os.environ.items()
           if not name.startswith((env_name("CODETEAM_ZONE").removesuffix("ZONE"), "ZONE_", "MAKE", "GIT_"))
           and name != "MFLAGS"}
    env.update(HOME=str(tmp_path), MAKEFILES=str(root / "zone/zone.mk"),
               ZONE_ENV_TOOL=str(root / "bin/zone-tool"))
    if wait:
        manifest = tmp_path / "team.toml"
        manifest.write_text("[land]\nlock_wait_deadline_s = 1\n")
        env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    subprocess.run(["git", "init", str(main)], env=env, check=True, capture_output=True, text=True)
    (main / "tracked").write_text("tracked")
    subprocess.run(["git", "add", "tracked"], cwd=main, env=env, check=True, capture_output=True, text=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-m", "initial"],
                   cwd=main, env=env, check=True, capture_output=True, text=True)
    subprocess.run(["git", "worktree", "add", "--detach", str(worktree)],
                   cwd=main, env=env, check=True, capture_output=True, text=True)
    gitdir = Path((worktree / ".git").read_text().strip().removeprefix("gitdir: "))
    (gitdir / "wuji-folder.json").write_text(json.dumps(record))
    output = worktree / "pkg/__pycache__/x"
    output.parent.mkdir(parents=True)
    output.write_text("keep")
    files = LocalFiles()
    holder = files.lock(main / ".git/codeteam-zit-zone%2Fz.lock", timeout=0) if held else None
    if held:
        assert holder is not None
    try:
        args = ["/usr/bin/make", "zone-clean", f"ZONE_ROOT={worktree}", f"ZONE_TOOL={root / 'bin/zone-tool'}"]
        if not wait:
            args.append("ZONE_CLEAN_NO_WAIT=1")
        start = time.monotonic()
        process = subprocess.Popen(args, cwd=worktree, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=10)
            completed = True
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
            completed = False
        assert completed, "zone-clean exceeded the manifest deadline"
        if wait:
            assert time.monotonic() - start >= 0.8
        if held:
            assert process.returncode == 2
            assert "zone-clean: held by an unrecorded holder" in stdout.splitlines()
            assert "REFUSED:" not in stderr
        else:
            assert process.returncode != 0
            assert (f"zone-clean: REFUSED: {worktree} is a zone folder whose Wuji record names no zone; "
                    "nothing removed") in stderr.splitlines()
        assert output.exists()
    finally:
        if holder is not None:
            files.unlock(holder)
