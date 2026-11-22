import importlib
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile

import pytest


MANAGERS = ("pnpm", "npm", "yarn", "npx", "bun", "corepack")
CASES = [
    pytest.param(manager, scenario, "", id=f"{manager}-{scenario}")
    for manager in MANAGERS
    for scenario in ("allowed", "home", "outside-protected", "outside-free", "no-root")
] + [
    pytest.param(manager, "override", flag, id=f"{manager}-{flag}")
    for manager, flag in (
        ("pnpm", "--dir "), ("npm", "--prefix "), ("yarn", "--dir="),
        ("npx", "-C "), ("bun", "--prefix="), ("corepack", "--dir "),
    )
] + [
    pytest.param(manager, scenario, "", id=f"{manager}-{scenario}")
    for manager in ("pnpm", "npm")
    for scenario in ("orc-allowed", "orc-home")
] + [
    pytest.param(manager, "global", command, id=case_id)
    for manager, command, case_id in (
        ("npm", "npm -g install left-pad", "npm-global-short"),
        ("npm", "npm --location=global install left-pad", "npm-global-location"),
        ("npm", "npm install --global=true left-pad", "npm-global-true"),
        ("pnpm", "pnpm add -g left-pad", "pnpm-global-short"),
        ("pnpm", "pnpm add -g=true left-pad", "pnpm-global-short-true"),
        ("yarn", "yarn global add left-pad", "yarn-global"),
        ("yarn", "yarn --registry https://example.invalid global add left-pad", "yarn-registry-global"),
    )
]


@pytest.fixture
def guard(tmp_path, monkeypatch, request):
    home = tmp_path.resolve()
    scenario = request.node.callspec.params["scenario"]
    for key in os.environ:
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_json = team / "team/team.json"
    team_json.parent.mkdir(parents=True)
    team_json.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    a = wt / "packages/kits/AKit/app"
    b = wt / "packages/kits/BKit/app"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    monkeypatch.setenv("CODETEAM_ZONE", "packages/kits/AKit")
    monkeypatch.setenv("CODETEAM_HOME", str(wt))
    if scenario.startswith("orc-"):
        wt = home / "devlop/x/repo"
        a = wt / "app"
        a.mkdir(parents=True)
        (wt / ".git").mkdir()
        monkeypatch.setenv("CODETEAM_SESSION", "orc")
        monkeypatch.setenv("CODETEAM_MANIFEST", str(home / "manifest.toml"))
    else:
        monkeypatch.setenv("CODETEAM_SESSION", "AKit")
        monkeypatch.setenv("CODETEAM_SWT", str(wt))

    cwd, root = a, None
    if scenario in ("allowed", "orc-allowed", "override", "global"):
        (a / "package.json").write_text("{}")
    if scenario in ("home", "orc-home"):
        root = home
    elif scenario == "override":
        root = b
    elif scenario == "outside-protected":
        cwd = root = home / "devlop/outside/app"
    elif scenario == "outside-free":
        cwd = root = home / "elsewhere"
    elif scenario == "no-root":
        no_root = tempfile.TemporaryDirectory(prefix="zone-guard-no-root-", dir="/private/tmp")
        request.addfinalizer(no_root.cleanup)
        cwd = Path(no_root.name).resolve()
    cwd.mkdir(parents=True, exist_ok=True)
    if root is not None:
        root.mkdir(parents=True, exist_ok=True)
        (root / "package.json").write_text("{}")
    if scenario == "no-root" and any(
        (p / marker).exists() for p in (cwd, *cwd.parents)
        for marker in ("package.json", "pnpm-workspace.yaml")
    ):
        pytest.skip("a project marker exists above the no-root fixture")

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            monkeypatch.delitem(sys.modules, name)
    decide = importlib.import_module("zone_guard.decide").decide
    yield decide, cwd, root
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            sys.modules.pop(name, None)


@pytest.mark.parametrize("manager,scenario,flag", CASES)
def test_package_manager_project_root(guard, manager, scenario, flag):
    decide, cwd, root = guard
    target = flag + shlex.quote(str(root)) + " " if scenario == "override" else ""
    command = flag if scenario == "global" else f"{manager} {target}install"
    refusal = decide("Bash", {"command": command}, str(cwd))
    if scenario in ("allowed", "orc-allowed"):
        assert refusal is None
    else:
        assert refusal is not None
        if root is not None:
            assert f"`{root}`" in refusal
        if root is not None or scenario == "global":
            assert manager in refusal
