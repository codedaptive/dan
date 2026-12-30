# codechi:test zit
import json
import shlex
import sys
from pathlib import Path

import pytest

from dan.landing.cases.attribute_commands import attribute_commands
from dan.landing.cases.pinned_ccwko import pinned_ccwko
from dan.landing.cases.real_join_case import real_join_case


def test_independent_approved_changes_share_a_combined_integration_run(tmp_path, monkeypatch, request):
    setup = real_join_case(tmp_path, monkeypatch, request.addfinalizer, feature=True, native_receipts=True)
    pinned_ccwko(tmp_path / "home")
    Path(setup.ports.promotion_store).mkdir(parents=True, exist_ok=True)
    attribute_commands(setup, monkeypatch)
    command, git, repo = setup.command, setup.git, setup.repo
    requests = {"app": "a", "web": "b", "db": "c"}
    changes = {}
    for zone, wo in requests.items():
        command("wo-cut", zone, wo, "--goal", "goal", "--done", "done")
        setup.change(zone, wo)
        command("join", wo)
        command("zit", zone)
        command("squash", zone)
        change = setup.ports.history.squash_out(repo, repo, "main", f"zone/{zone}")
        assert change is not None
        change, commit = setup.ports.history.resolve_revision(repo, change)
        command("approve", change, commit)
        changes[zone] = change

    combined_test = tmp_path / "test_combined.py"
    combined_test.write_text(
        "from pathlib import Path\n\n"
        "def test_all_three_changes():\n"
        "    assert Path('app/a.py').read_text() == \"value = 'a'\\n\"\n"
        "    assert Path('web/b.py').read_text() == \"value = 'b'\\n\"\n"
        "    assert Path('db/c.py').read_text() == \"value = 'c'\\n\"\n"
        f"    with Path({str(tmp_path / 'combined-runs')!r}).open('a') as runs:\n"
        "        runs.write('combined\\n')\n"
    )
    makefile = tmp_path / "combined.mk"
    makefile.write_text("combined:\n\t@" + shlex.quote(sys.executable) + " -m pytest -q -p no:cacheprovider "
                        + shlex.quote(str(combined_test)) + "\n")
    test_command = f"make --no-print-directory -f {shlex.quote(str(makefile))} combined"
    manifest = setup.manifest
    manifest.write_text(manifest.read_text().replace(
        'test = "make --no-print-directory zone-test-one DIR={dir}"', f"test = {json.dumps(test_command)}"))

    command("land-change", "--all")
    waiting = setup.team.dir / "v55-landing.json"
    record = json.loads(waiting.read_text())
    batch = record["batch"]
    assert {member["change_id"] for member in batch} == set(changes.values())
    assert len(batch) == 3
    assert len(record["g7"]) == 1
    landed = set()
    for member in batch:
        landed.add(member["zone"])
        for zone, wo in requests.items():
            path = f"{zone}/{wo}.py"
            if zone in landed:
                assert git(repo, "show", f"{member['position']}:{path}") == f"value = '{wo}'"
            else:
                assert git(repo, "ls-tree", member["position"], path) == ""

    assert not (tmp_path / "combined-runs").exists()
    with pytest.raises(SystemExit) as result:
        command("combined-tests-run")
    assert result.value.code == 0
    assert (tmp_path / "combined-runs").read_text().splitlines() == ["combined"]
    assert json.loads(waiting.read_text())["g7_failed"] == []
