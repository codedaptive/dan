"""Interface extraction and its public check command against real source/config files."""
import pytest


def test_extract(interface_repo, interface_api):
    repo, manifest, files, teams_root, launchd_dir, _, _ = interface_repo
    result = interface_api.extract(repo, manifest, files, teams_root, launchd_dir)
    expected = {
        "Commands": ["tool", "tool --verbose", "tool sync", "tool sync --dry-run", "tool target"],
        "Imported by other lanes": ["libmod.helper", "libmod.other", "tool.plan", "tool.render", "tool.status",
                                    "tool.sync_all"],
        "Fixed paths": ["bin/tool", "share/libmod.py", "share/team.py", "share/zone.py"],
        "Records and state files": ["state.json"],
        "Environment variables": ["CT_HOME"],
    }
    assert set(result) == {"a", "b"}
    assert list(result["a"]) == list(expected)
    assert list(result["b"]) == list(expected)
    assert result["a"] == expected
    assert {
        "helper up", "helper up manifest", "helper up --resume", "helper status", "helper status manifest",
        "helper watch --now", "helper await --now", "dispatch test-one", "dispatch job", "dispatch job submit",
    }.issubset(result["b"]["Commands"])


@pytest.mark.parametrize("path,old,new,status,expected", [
    (None, None, None, 0, []),
    ("bin/tool", "sync.add_argument('--dry-run')\n", "", 1, ["MISSING a Commands: tool sync --dry-run"]),
    ("consumer/user.py", "from libmod import helper\n", "", 1, ["MISSING a Imported by other lanes: libmod.helper"]),
    ("consumer/user.py", "v1.render()\n", "", 1, ["MISSING a Imported by other lanes: tool.render"]),
    ("share/libmod.py", "def helper(): pass\n", "", 1, ["MISSING a Imported by other lanes: libmod.helper"]),
    ("zone/zone.mk", "share/zone.py", "unowned/zone.py", 1, ["MISSING a Fixed paths: share/zone.py"]),
    ("bin/tool", "state = 'state.json'\n", "", 1, ["MISSING a Records and state files: state.json"]),
    ("bin/tool", "home = os.getenv('CT_HOME')\n", "", 1, ["MISSING a Environment variables: CT_HOME"]),
], ids=["unchanged", "flag", "import", "loaded-call", "definition", "fixed-path", "record", "environment"])
def test_main(interface_repo, interface_api, capsys, path, old, new, status, expected):
    repo, manifest, files, teams_root, launchd_dir, manifest_path, docs = interface_repo
    for lane, sections in interface_api.extract(repo, manifest, files, teams_root, launchd_dir).items():
        (docs / f"{lane}.md").write_text(interface_api.render(lane, sections))
    if path is not None:
        source = repo / path
        source.write_text(source.read_text().replace(old, new))
    actual = interface_api.main([
        "--repo", str(repo), "--manifest", str(manifest_path), "--docs", str(docs),
        "--teams-root", str(teams_root), "--launchd-dir", str(launchd_dir),
    ], files=files)
    assert actual == status
    assert [line for line in capsys.readouterr().out.splitlines() if line.startswith("MISSING ")] == expected
