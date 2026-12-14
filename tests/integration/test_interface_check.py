"""Interface extraction and its public check command against real source/config files.

Over 150 lines to retain the full extraction snapshot and all 18 public-command mutation rows,
including the seven provider-scope regressions; setup remains in the folder's shared conftest.
"""

import pytest


def test_extract(interface_repo, interface_api):
    repo, manifest, files, teams_root, launchd_dir, _, _ = interface_repo
    result = interface_api.extract(repo, manifest, files, teams_root, launchd_dir)
    expected = {
        "Commands": ["tool", "tool --verbose", "tool sync", "tool sync --dry-run", "tool target"],
        "Imported by other lanes": [
            "libmod.helper",
            "libmod.other",
            "tool.plan",
            "tool.render",
            "tool.status",
            "tool.sync_all",
        ],
        "Fixed paths": ["bin/tool", "share/libmod.py", "share/team.py", "share/zone.py"],
        "Records and state files": ["state.json"],
        "Environment variables": ["CODETEAM_LIMIT", "CODETEAM_STORE", "CODETEAM_WINDOW", "CT_HOME"],
    }
    assert set(result) == {"a", "b"}
    assert list(result["a"]) == list(expected)
    assert list(result["b"]) == list(expected)
    assert result["a"] == expected
    assert {
        "helper up",
        "helper up manifest",
        "helper up --resume",
        "helper status",
        "helper status manifest",
        "helper watch --now",
        "helper await --now",
        "dispatch test-one",
        "dispatch job",
        "dispatch job submit",
    }.issubset(result["b"]["Commands"])


@pytest.mark.parametrize(
    "path,old,new,status,expected",
    [
        pytest.param(None, None, None, 0, [], id="unchanged"),
        pytest.param(
            "bin/tool",
            "sync.add_argument('--dry-run')\n",
            "",
            1,
            ["MISSING a Commands: tool sync --dry-run"],
            id="flag",
        ),
        pytest.param(
            "consumer/user.py",
            "from libmod import helper\n",
            "",
            1,
            ["MISSING a Imported by other lanes: libmod.helper"],
            id="import",
        ),
        pytest.param(
            "consumer/user.py",
            "v1.render()\n",
            "",
            1,
            ["MISSING a Imported by other lanes: tool.render"],
            id="loaded-call",
        ),
        pytest.param(
            "share/libmod.py",
            "def helper(): pass\n",
            "",
            1,
            ["MISSING a Imported by other lanes: libmod.helper"],
            id="definition",
        ),
        pytest.param(
            "share/libmod.py",
            "def helper(): pass\n",
            "def outer():\n    def helper(): pass\n",
            1,
            ["MISSING a Imported by other lanes: libmod.helper"],
            id="local-definition",
        ),
        pytest.param(
            "share/libmod.py",
            "def helper(): pass\n",
            "class View:\n    def __getattr__(self, n): pass\n",
            1,
            ["MISSING a Imported by other lanes: libmod.helper"],
            id="class-getattr",
        ),
        pytest.param(
            "share/libmod.py", "def helper(): pass\n", "def __getattr__(n): pass\n", 0, [], id="module-getattr"
        ),
        pytest.param(
            "share/libmod.py",
            "def helper(): pass\n",
            "def setup():\n    global helper\n    helper = 1\n",
            0,
            [],
            id="global-binding",
        ),
        pytest.param(
            "share/libmod.py",
            "def helper(): pass\n",
            "def outer(value=(helper := 1)): pass\n",
            0,
            [],
            id="walrus-default",
        ),
        pytest.param(
            "share/libmod.py",
            "def helper(): pass\n",
            "@(helper := staticmethod)\ndef outer(): pass\n",
            0,
            [],
            id="walrus-decorator",
        ),
        pytest.param(
            "share/libmod.py",
            "def helper(): pass\n",
            "class View((helper := object)): pass\n",
            0,
            [],
            id="walrus-class-base",
        ),
        pytest.param(
            "zone/zone.mk",
            "share/zone.py",
            "unowned/zone.py",
            1,
            ["MISSING a Fixed paths: share/zone.py"],
            id="fixed-path",
        ),
        pytest.param(
            "bin/tool", "state = 'state.json'\n", "", 1, ["MISSING a Records and state files: state.json"], id="record"
        ),
        pytest.param(
            "bin/tool",
            "home = os.getenv('CT_HOME')\n",
            "",
            1,
            ["MISSING a Environment variables: CT_HOME"],
            id="environment",
        ),
        pytest.param(
            "bin/tool",
            "limit = env.get('CODETEAM_LIMIT')\n",
            "",
            1,
            ["MISSING a Environment variables: CODETEAM_LIMIT"],
            id="environment-mapping",
        ),
        pytest.param(
            "bin/tool",
            "stored = env['CODETEAM_STORE']\n",
            "",
            1,
            ["MISSING a Environment variables: CODETEAM_STORE"],
            id="environment-subscript",
        ),
        pytest.param(
            "bin/tool",
            "WINDOW_ENV = 'CODETEAM_WINDOW'\n",
            "",
            1,
            ["MISSING a Environment variables: CODETEAM_WINDOW"],
            id="environment-constant",
        ),
    ],
)
def test_main(interface_repo, interface_api, capsys, path, old, new, status, expected):
    repo, manifest, files, teams_root, launchd_dir, manifest_path, docs = interface_repo
    for lane, sections in interface_api.extract(repo, manifest, files, teams_root, launchd_dir).items():
        (docs / f"{lane}.md").write_text(interface_api.render(lane, sections))
    if path is not None:
        source = repo / path
        source.write_text(source.read_text().replace(old, new))
    actual = interface_api.main(
        [
            "--repo",
            str(repo),
            "--manifest",
            str(manifest_path),
            "--docs",
            str(docs),
            "--teams-root",
            str(teams_root),
            "--launchd-dir",
            str(launchd_dir),
        ],
        files=files,
    )
    assert actual == status
    assert [line for line in capsys.readouterr().out.splitlines() if line.startswith("MISSING ")] == expected


def test_loop_scheduler_and_program_bindings(interface_repo, interface_api):
    repo, _, _, teams_root, launchd_dir, _, _ = interface_repo
    sources = {
        "lib/dan/testing/scheduler.py": 'sample = env["CODETEAM_FIXTURE"]',
        "lib/dan/scheduler/runtime_backup.py": 'log = root / "backup.log"',
        "lib/dan/scheduler/prepare_point.py": 'window = settings["CODETEAM_CTX_WINDOW"]',
        "v2/codeteam2/program.py": (
            'model = partial(machine_path, "CODETEAM_MODEL_TURNS", "model-turns.json")\n'
            'resume = functools.partial(machine_path, "CODETEAM_RESUME_TURN", "resume-turn.json")\n'
            'ignored = call(other, "CODETEAM_UNRELATED")'
        ),
    }
    for name, source in sources.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(source)
    manifest = {"lanes": [{"name": "loop", "owns": ["lib/dan/scheduler", "lib/dan/testing", "v2/codeteam2/[!d]*"]}]}
    loop = interface_api.extract(repo, manifest, list(sources), teams_root, launchd_dir)["loop"]
    assert "backup.log" in loop["Records and state files"]
    assert loop["Environment variables"] == ["CODETEAM_CTX_WINDOW", "CODETEAM_MODEL_TURNS", "CODETEAM_RESUME_TURN"]


def test_land_loop_imports(interface_repo, interface_api):
    repo, _, _, teams_root, launchd_dir, _, _ = interface_repo
    sources = {
        "bin/land_v55/session/use.py": (
            'writer = host.loop_module("plugin_ports").register\n'
            'client = loop_module(name="herdr").Herdr(session)\n'
            'program = host.loop_module("program")\n'
            'team = program.open_team(path)\n'
            'host.loop_module("herdr").removed()\n'
            'host.loop_module("herdr.extra")\n'
        ),
        "v2/codeteam2/plugin_ports.py": "def register(): pass",
        "v2/codeteam2/program.py": "def open_team(path): pass",
        "v2/codeteam2/herdr/__init__.py": "from .client import Herdr",
        "v2/codeteam2/herdr/extra.py": "",
    }
    for name, source in sources.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(source)
    manifest = {"lanes": [{"name": "loop", "path": "v2/codeteam2"}, {"name": "runtime", "path": "bin/land_v55"}]}
    loop = interface_api.extract(repo, manifest, list(sources), teams_root, launchd_dir)["loop"]
    assert loop["Imported by other lanes"] == [
        "codeteam2.herdr.Herdr", "codeteam2.herdr.extra", "codeteam2.plugin_ports.register", "codeteam2.program.open_team",
    ]
