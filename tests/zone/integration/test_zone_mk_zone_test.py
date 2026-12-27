# codechi:test zit
import subprocess

import pytest


@pytest.mark.parametrize("repo_makefile, pkg_code, rust_code, expected_code, expected_lines", [
    pytest.param(True, 1, 0, 2, ["zone-test: pkg exit 2"], id="repo-makefile-first-fails"),
    pytest.param(True, 0, 0, 0, [], id="repo-makefile-both-pass"),
    pytest.param(False, 4, 0, 4, ["zone-test: pkg exit 4"], id="fallback-first-waits"),
    pytest.param(False, 0, 3, 3, ["zone-test: pkg/rust exit 3"], id="fallback-second-fails"),
    pytest.param(False, 4, 3, 4, ["zone-test: pkg exit 4", "zone-test: pkg/rust exit 3"],
                 id="fallback-both-fail"),
])
def test_zone_mk_zone_test(tmp_path, zone_mk_tools, repo_makefile, pkg_code, rust_code, expected_code,
                           expected_lines):
    repo = tmp_path / "repo"
    repo.mkdir()
    if repo_makefile:
        (repo / "Makefile").write_text(
            ".PHONY: test-one\ntest-one:\n"
            "\t@printf '%s\\n' '$(DIR)' >> dirs.log\n"
            f"\t@case '$(DIR)' in pkg) exit {pkg_code};; *) exit {rust_code};; esac\n"
        )
    env, zone_tool, _ = zone_mk_tools(
        'case "$1" in\n'
        '  job) while [ "$1" != -- ]; do shift; done; shift; "$@"; rc=$?; '
        'printf "%s\\n" "$rc" >> job.log; exit $rc ;;\n'
        '  test-one) printf "%s\\n" "$2" >> dirs.log; '
        f'case "$2" in pkg) exit {pkg_code};; *) exit {rust_code};; esac ;;\n'
        'esac\n'
    )
    result = subprocess.run(["/usr/bin/make", "zone-test", "ZONE=pkg", f"ZONE_ROOT={repo}",
                             f"ZONE_TOOL={zone_tool}"], cwd=repo, env=env, capture_output=True, text=True)
    assert (repo / "dirs.log").read_text().splitlines() == ["pkg", "pkg/rust"]
    assert (repo / "job.log").read_text().splitlines() == [str(expected_code)]
    assert result.returncode == (2 if expected_code else 0), result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if line.startswith("zone-test: ")] == expected_lines
    assert not any(line.startswith("zone-test-exit") for line in lines)
