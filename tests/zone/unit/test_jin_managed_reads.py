# codechi:test zut
import json

import pytest

from dan.paths.env_name import env_name
from dan.testing.zone import Checkout
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_test_status import cmd_test_status


MANAGED = {
    "request": "wo/pkg/req",
    "zone": "zwt/pkg",
    "integration": "jj-integration",
    "request-no-record": "wo/pkg/req",
    "request-wrong-tree": "wo/pkg/req",
    "zone-no-base-branch": "zwt/pkg",
    "integration-wrong-worktree-root": "jj-integration",
}
ANSWERS = {
    0: {"exit": 0, "findings": [], "receipts": ["receipt abc"]},
    1: {"exit": 1, "findings": ["not proven: no receipt"]},
}


def arrange(p, home, case):
    root = home / MANAGED.get(case, "outside")
    manifest = home / "team.toml"
    worktree_root = home / "elsewhere" if case == "integration-wrong-worktree-root" else home
    p.files.ensure_folder(root)
    p.files.write_text(manifest, f'worktree_root = "{worktree_root}"\nbase = "develop-1.2.x"\n[land]\njin = 2\n')
    p.env.update({env_name("CODETEAM_MANIFEST"): str(manifest), env_name("CODETEAM_ZONE"): "pkg"})
    p.cwd = root
    p.git.init(str(root))
    Checkout(p, {"pkg/x": "ok"})
    if case != "zone-no-base-branch":
        p.git.update_ref(str(root), "refs/heads/develop-1.2.x", "HEAD")
    if case in ("request", "request-wrong-tree"):
        tree = home / "other" if case == "request-wrong-tree" else root
        record = home / "land/wo/req.json"
        p.files.ensure_folder(record.parent)
        p.files.write_text(record, json.dumps({"tree": str(tree), "zone": "pkg", "base": p.git.resolve(str(root))}))
    return root


def assert_no_answer(p, lines):
    assert lines
    assert not [line for line in lines
                if line in ("proven", "not proven") or line.startswith(("covered:", "not covered:"))]
    assert not [call for call in p.jin.calls if call[0] in ("proven", "prove")]
    assert not p.proc.processes
    assert not p.files.exists(p.queue)


@pytest.mark.parametrize("case,code,expected", [
    *[pytest.param(case, 2, None, id=case) for case in MANAGED],
    pytest.param("outside", 0, ["proven", "receipt abc"], id="outside-proven"),
    pytest.param("outside", 1, ["not proven", "not proven: no receipt"], id="outside-not-proven"),
])
def test_test_status_managed_reads(zone_ports, tmp_path, capsys, case, code, expected):
    p = zone_ports
    root = arrange(p, tmp_path, case)
    p.jin.proven_answer = ANSWERS[1 if code == 1 else 0]

    result = cmd_test_status([], ports=p)

    output = capsys.readouterr()
    lines = (output.out + output.err).splitlines()
    assert result == code
    if case in MANAGED:
        assert_no_answer(p, lines)
    else:
        assert lines == expected
        assert p.jin.calls == [("proven", root, "zut", "pkg", p.env)]


@pytest.mark.parametrize("case,code,verdict", [
    *[pytest.param(case, 2, None, id=case) for case in MANAGED],
    pytest.param("outside", 0, "covered:", id="outside-covered"),
    pytest.param("outside", 1, "not covered:", id="outside-not-covered"),
])
def test_covered_managed_reads(zone_ports, tmp_path, capsys, case, code, verdict):
    p = zone_ports
    root = arrange(p, tmp_path, case)
    p.jin.proven_answer = ANSWERS[1 if code == 1 else 0]

    result = cmd_covered([], ports=p)

    output = capsys.readouterr()
    lines = (output.out + output.err).splitlines()
    assert result == code
    if case in MANAGED:
        assert_no_answer(p, lines)
    else:
        assert len(lines) == 1 and lines[0].startswith(verdict)
        assert p.jin.calls == [("proven", root, "zut", "pkg", p.env)]
