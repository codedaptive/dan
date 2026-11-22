"""scripts/interface_check.py and the extractor behind it, on a small repo written to a temporary folder."""
import json
import plistlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from interface.extract import extract  # noqa: E402  (scripts/ is put on the path above)
from interface.missing import missing  # noqa: E402
from interface.render import render  # noqa: E402
from interface_check import main  # noqa: E402


@pytest.fixture
def interface_repo(tmp_path):
    repo = tmp_path / "repo"
    teams_root = tmp_path / "teams-root"
    launchd_dir = tmp_path / "launchd"
    docs = repo / "docs" / "interfaces"
    manifest = {
        "lanes": [
            {"name": "a", "path": ".", "owns": ["bin/tool", "share/libmod.py", "share/zone.py", "share/team.py"]},
            {"name": "b", "path": "consumer", "owns": []},
        ]
    }
    sources = {
        "bin/tool": (
            "import argparse\nimport os\n"
            "parser = argparse.ArgumentParser()\n"
            "parser.add_argument('--verbose')\n"
            "parser.add_argument('target')\n"
            "sub = parser.add_subparsers()\n"
            "sync = sub.add_parser('sync')\n"
            "sync.add_argument('--dry-run')\n"
            "state = 'state.json'\n"
            "home = os.getenv('CT_HOME')\n"
            "def render(): pass\ndef sync_all(): pass\ndef status(): pass\ndef plan(): pass\n"
        ),
        "consumer/bin/helper": (
            "import argparse\n"
            "def main():\n"
            "    parser = argparse.ArgumentParser()\n"
            "    sub = parser.add_subparsers()\n"
            "    def p(name):\n"
            "        sp = sub.add_parser(name)\n"
            "        sp.add_argument('manifest')\n"
            "        return sp\n"
            "    sp = p('up')\n"
            "    sp.add_argument('--resume', action='store_true')\n"
            "    p('status')\n"
            "    for name in ('watch', 'await'):\n"
            "        sp = p(name)\n"
            "        sp.add_argument('--now')\n"
        ),
        "consumer/bin/dispatch": (
            "def cmd_test_one(): pass\n"
            "def cmd_job(): pass\n"
            "def cmd_job_submit(): pass\n"
            "COMMANDS = {'test-one': cmd_test_one, 'job': cmd_job}\n"
            "JOB_VERBS = {'submit': cmd_job_submit}\n"
        ),
        "share/libmod.py": "def helper(): pass\ndef other(): pass\n",
        "share/zone.py": "",
        "share/team.py": "",
        "consumer/user.py": (
            "from pathlib import Path\nimport importlib.util\n"
            "from libmod import helper\nimport libmod\n"
            "ROOT = Path(__file__).parent.parent\n"
            "def load(path):\n"
            "    spec = importlib.util.spec_from_file_location('tool', path)\n"
            "    return importlib.util.module_from_spec(spec)\n"
            "v1 = load(ROOT / 'bin' / 'tool')\n"
            "libmod.other()\nv1.render()\n"
        ),
        # A split: one module binds the loaded tool, a package re-exports it, and others import it by name.
        "consumer/pkg/__init__.py": "from .load_tool import v1\n",
        "consumer/pkg/load_tool.py": (
            "import importlib.machinery\nimport importlib.util\nfrom pathlib import Path\n"
            "def load_tool():\n"
            "    loader = importlib.machinery.SourceFileLoader('tool', str(Path('bin') / 'tool'))\n"
            "    return importlib.util.module_from_spec(importlib.util.spec_from_loader('tool', loader))\n"
            "v1 = load_tool()\n"
        ),
        "consumer/pkg/use.py": "from .load_tool import v1\nv1.sync_all()\n",
        # A shared namespace: a helper in one package file, called with no import from another (bin/land_v55/core).
        "bin/ns/__init__.py": "",
        "bin/ns/shared/__init__.py": "",
        "bin/ns/shared/load_tool.py": (
            "def tool_mod():\n"
            "    loader = importlib.machinery.SourceFileLoader('tool', str(HERE / 'tool'))\n"
            "    return importlib.util.module_from_spec(importlib.util.spec_from_loader('tool', loader))\n"
        ),
        "bin/ns/q/__init__.py": "",
        "bin/ns/q/use.py": "def run():\n    zt = tool_mod()\n    return zt.plan()\n",
        "consumer/pkg/sub/deep.py": "from .. import v1 as tool\ntool.status()\n",
        "zone/zone.mk": "TOOL = share/zone.py\n",
        "teams/mortar.toml": 'command = "share/team.py"\n',
    }
    for name, text in sources.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    hook = teams_root / "team-x" / "w" / ".claude" / "settings.json"
    hook.parent.mkdir(parents=True)
    hook.write_text(json.dumps({"hooks": {"PreToolUse": [{"hooks": [
        {"command": str(repo / "share" / "libmod.py")}
    ]}]}}))
    launchd_dir.mkdir()
    with (launchd_dir / "tool.plist").open("wb") as stream:
        plistlib.dump({"ProgramArguments": [str(repo / "bin" / "tool")]}, stream)
    manifest_path = repo / "manifest.toml"
    manifest_path.write_text(
        '[[lanes]]\nname = "a"\npath = "."\n'
        'owns = ["bin/tool", "share/libmod.py", "share/zone.py", "share/team.py"]\n'
        '[[lanes]]\nname = "b"\npath = "consumer"\nowns = []\n'
    )
    docs.mkdir(parents=True)
    return repo, manifest, list(sources), teams_root, launchd_dir, manifest_path, docs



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
        ("share/libmod.py", "def helper(): pass\n", "", ["Imported by other lanes: libmod.helper"]),
        ("share/libmod.py", "def helper(): pass\n", "def outer():\n    def helper(): pass\n",
         ["Imported by other lanes: libmod.helper"]),
        ("share/libmod.py", "def helper(): pass\n", "class View:\n    def __getattr__(self, n): pass\n",
         ["Imported by other lanes: libmod.helper"]),
        ("share/libmod.py", "def helper(): pass\n", "def __getattr__(n): pass\n", []),
        ("share/libmod.py", "def helper(): pass\n", "def setup():\n    global helper\n    helper = 1\n", []),
        pytest.param("share/libmod.py", "def helper(): pass\n", "def outer(value=(helper := 1)): pass\n", [],
                     id="walrus-default"),
        pytest.param("share/libmod.py", "def helper(): pass\n", "@(helper := staticmethod)\ndef outer(): pass\n", [],
                     id="walrus-decorator"),
        pytest.param("share/libmod.py", "def helper(): pass\n", "class View((helper := object)): pass\n", [],
                     id="walrus-class-base"),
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
