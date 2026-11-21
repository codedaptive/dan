import json
import plistlib

import pytest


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
