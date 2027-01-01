# codechi:test zut
import json

import pytest

from dan.paths.env_name import env_name
from dan.testing.zone import Checkout
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_test_status import cmd_test_status


@pytest.mark.parametrize("command,controls", [
    pytest.param(cmd_test_status, {0: ["proven", "receipt abc"], 1: ["not proven", "not proven: no receipt"]},
                 id="test-status"),
    pytest.param(cmd_covered, {0: ["covered:"], 1: ["not covered:"]}, id="covered"),
])
@pytest.mark.parametrize("case,folder,code", [
    pytest.param("request", "wo/pkg/req", 2, id="request"),
    pytest.param("zone", "zwt/pkg", 2, id="zone"),
    pytest.param("integration", "jj-integration", 2, id="integration"),
    pytest.param("request-no-record", "wo/pkg/req", 2, id="request-no-record"),
    pytest.param("request-wrong-tree", "wo/pkg/req", 2, id="request-wrong-tree"),
    pytest.param("zone-no-base-branch", "zwt/pkg", 2, id="zone-no-base-branch"),
    pytest.param("integration-wrong-root", "jj-integration", 2, id="integration-wrong-worktree-root"),
    pytest.param("outside-proven", "outside", 0, id="outside-proven"),
    pytest.param("outside-not-proven", "outside", 1, id="outside-not-proven"),
])
def test_jin_managed_reads(zone_ports, tmp_path, capsys, command, controls, case, folder, code):
    p = zone_ports
    root = tmp_path / folder
    manifest = tmp_path / "team.toml"
    worktree_root = tmp_path / "elsewhere" if case == "integration-wrong-root" else tmp_path
    p.files.ensure_folder(root)
    p.files.write_text(manifest, f'worktree_root = "{worktree_root}"\nbase = "develop-1.2.x"\n[land]\njin = 2\n')
    p.env.update({env_name("CODETEAM_MANIFEST"): str(manifest), env_name("CODETEAM_ZONE"): "pkg"})
    p.cwd = root
    p.git.init(str(root))
    checkout = Checkout(p, {"pkg/x": "ok"})
    base = p.git.resolve(str(root))
    if case != "zone-no-base-branch":
        p.git.update_ref(str(root), "refs/heads/develop-1.2.x", base)
    checkout.write("pkg/x", "changed")
    p.git.stage(str(root))
    p.git.commit(str(root), "change")
    if case in ("request", "request-wrong-tree"):
        tree = tmp_path / "other" if case == "request-wrong-tree" else root
        record = tmp_path / "land/wo/req.json"
        p.files.ensure_folder(record.parent)
        p.files.write_text(record, json.dumps({"tree": str(tree), "zone": "pkg", "base": base}))
    p.jin.proven_answer = ({"exit": 1, "findings": ["not proven: no receipt"]} if code == 1
                           else {"exit": 0, "findings": [], "receipts": ["receipt abc"]})

    result = command([], ports=p)

    output = capsys.readouterr()
    lines = (output.out + output.err).splitlines()
    assert result == code
    if code == 2:
        message = "\n".join(lines)
        if case in ("request", "zone", "integration"):
            assert "proven" in message and base in message
            assert "unavailable" not in message
        else:
            assert "comparison base unavailable" in message
        assert not any(line in ("proven", "not proven") or line.startswith(("covered:", "not covered:"))
                       for line in lines)
        assert not [call for call in p.jin.calls if call[0] in ("proven", "prove")]
        assert not p.proc.processes
        assert not p.files.exists(p.queue)
    else:
        assert len(lines) == len(controls[code])
        assert all(map(str.startswith, lines, controls[code]))
        assert p.jin.calls == [("proven", root, "zut", "pkg", p.env)]
