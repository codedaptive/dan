import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from interface_extract import extract, render
from interface_check import missing, main


@pytest.mark.parametrize(
    "lane, section, expected",
    [
        ("a", "Commands", ["tool", "tool --verbose", "tool sync", "tool sync --dry-run", "tool target"]),
        ("a", "Imported by other lanes", ["libmod.helper", "libmod.other", "tool.plan", "tool.render", "tool.status",
                                            "tool.sync_all"]),
        ("a", "Fixed paths", ["bin/tool", "share/libmod.py", "share/team.py", "share/zone.py"]),
        ("a", "Records and state files", ["state.json"]),
        ("a", "Environment variables", ["CT_HOME"]),
        pytest.param("b", "Commands", "helper up", id="helper-up"),
        pytest.param("b", "Commands", "helper up manifest", id="helper-up-manifest"),
        pytest.param("b", "Commands", "helper up --resume", id="helper-up-resume"),
        pytest.param("b", "Commands", "helper status", id="helper-status"),
        pytest.param("b", "Commands", "helper status manifest", id="helper-status-manifest"),
        pytest.param("b", "Commands", "helper watch --now", id="helper-watch-now"),
        pytest.param("b", "Commands", "helper await --now", id="helper-await-now"),
        pytest.param("b", "Commands", "dispatch test-one", id="dispatch-test-one"),
        pytest.param("b", "Commands", "dispatch job", id="dispatch-job"),
        pytest.param("b", "Commands", "dispatch job submit", id="dispatch-job-submit"),
    ],
)
def test_extract(interface_repo, lane, section, expected):
    repo, manifest, files, teams_root, launchd_dir, _, _ = interface_repo
    result = extract(repo, manifest, files, teams_root, launchd_dir)
    assert set(result) == {"a", "b"}
    assert list(result["a"]) == [
        "Commands", "Imported by other lanes", "Fixed paths",
        "Records and state files", "Environment variables",
    ]
    assert list(result["b"]) == list(result["a"])
    if isinstance(expected, str):
        assert expected in result[lane][section]
    else:
        assert result[lane][section] == expected


@pytest.mark.parametrize(
    "path, old, new, expected",
    [
        (None, None, None, []),
        ("bin/tool", "sync.add_argument('--dry-run')\n", "", ["Commands: tool sync --dry-run"]),
        ("consumer/user.py", "from libmod import helper\n", "", ["Imported by other lanes: libmod.helper"]),
        ("consumer/user.py", "v1.render()\n", "", ["Imported by other lanes: tool.render"]),
        ("zone/zone.mk", "share/zone.py", "unowned/zone.py", ["Fixed paths: share/zone.py"]),
        ("bin/tool", "state = 'state.json'\n", "", ["Records and state files: state.json"]),
        ("bin/tool", "home = os.getenv('CT_HOME')\n", "", ["Environment variables: CT_HOME"]),
    ],
)
def test_missing(interface_repo, path, old, new, expected):
    repo, manifest, files, teams_root, launchd_dir, _, _ = interface_repo
    doc = render("a", extract(repo, manifest, files, teams_root, launchd_dir)["a"])
    if path is not None:
        source = repo / path
        source.write_text(source.read_text().replace(old, new))
    current = extract(repo, manifest, files, teams_root, launchd_dir)["a"]
    assert missing(doc, current) == expected


@pytest.mark.parametrize("remove_flag, expected_status", [(False, 0), (True, 1)])
def test_main(interface_repo, capsys, remove_flag, expected_status):
    repo, manifest, files, teams_root, launchd_dir, manifest_path, docs = interface_repo
    for lane, sections in extract(repo, manifest, files, teams_root, launchd_dir).items():
        (docs / f"{lane}.md").write_text(render(lane, sections))
    if remove_flag:
        tool = repo / "bin" / "tool"
        tool.write_text(tool.read_text().replace("sync.add_argument('--dry-run')\n", ""))
    status = main([
        "--repo", str(repo), "--manifest", str(manifest_path), "--docs", str(docs),
        "--teams-root", str(teams_root), "--launchd-dir", str(launchd_dir),
    ], files=files)
    output = capsys.readouterr().out.splitlines()
    assert status == expected_status
    if remove_flag:
        assert "MISSING a Commands: tool sync --dry-run" in output
    else:
        assert not any(line.startswith("MISSING ") for line in output)
