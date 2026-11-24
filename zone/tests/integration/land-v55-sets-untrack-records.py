"""Set joins preserve test records without rewriting partner commits."""
import importlib
import subprocess

import pytest

sets_setup = importlib.import_module("land-v55-sets-setup")
repository_seed = sets_setup.repository_seed
sandbox = sets_setup.sandbox
pytestmark = sets_setup.pytestmark
set_with_lib_change = sets_setup.set_with_lib_change


def test_join_leaves_partner_record_on_g1_merge(set_with_lib_change):
    box, app, _ = set_with_lib_change
    box.jj("new", "zone/lib")
    (box.repo / ".test-record-legacy.json").write_text('{"legacy": true}\n')
    box.jj("--config", 'snapshot.auto-track="all()"', "describe", "-m", "legacy record")
    box.jj("bookmark", "move", "zone/lib", "--to", "@")
    lib = box.commit_id("zone/lib")
    assert box.jj("file", "show", "-r", "zone/lib", ".test-record-legacy.json").stdout == '{"legacy": true}\n'

    tree = box.cut("wa")
    (tree / "app/a.txt").write_text("application change\n")
    box.jj("commit", "-m", "application change", cwd=tree)
    first = box.land("join", "wa", expected=3)
    assert first.stdout.startswith("moved wa:")
    assert box.commit_id("zone/app") == app
    box.jj("sparse", "set", "--add", ".test-record-legacy.json", cwd=tree)
    (tree / ".test-record-0a1b.json").write_text('{"result": "PASS"}\n')

    assert (tree / ".test-record-legacy.json").read_text() == '{"legacy": true}\n'
    assert (tree / ".test-record-0a1b.json").read_text() == '{"result": "PASS"}\n'
    joined = subprocess.run([str(sets_setup.helpers.LAND), str(box.manifest), "join", "wa"],
                            cwd=box.repo, env=box.env, capture_output=True, text=True)
    assert joined.returncode == 0, f"{joined.stdout}\n{joined.stderr}"
    assert joined.stdout == "joined wa: zone/app\n"
    assert box.commit_id("zone/app") != app
    assert box.commit_id("zone/lib") == lib
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "application change\n"
    assert not tree.exists()
    paths = box.jj("file", "list", "-r", "zone/app").stdout.splitlines()
    assert not any(path.startswith(".test-record") for path in paths)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
