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
    pytest.param(f"{manager} install", scenario, (), scenario not in ("allowed",),
                 "{root}|" + manager if scenario not in ("allowed", "no-root") else "", "", id=f"{manager}-{scenario}")
    for manager in MANAGERS
    for scenario in ("allowed", "home", "outside-protected", "outside-free", "no-root")
] + [
    pytest.param(f"{manager} {flag}{{b}} install", "override", (), True, "{b}|" + manager, "", id=f"{manager}-{flag}")
    for manager, flag in (
        ("pnpm", "--dir "), ("npm", "--prefix "), ("yarn", "--dir="),
        ("npx", "-C "), ("bun", "--prefix="), ("corepack", "--dir "),
    )
] + [
    pytest.param(f"{manager} install", scenario, (), scenario == "orc-home",
                 "{root}|" + manager if scenario == "orc-home" else "", "", id=f"{manager}-{scenario}")
    for manager in ("pnpm", "npm") for scenario in ("orc-allowed", "orc-home")
] + [
    pytest.param(command, "global", (), True, token, absent, id=case_id)
    for command, token, absent, case_id in (
        ("npm -g install left-pad", "npm", "", "npm-global-short"),
        ("npm --location=global install left-pad", "npm", "", "npm-global-location"),
        ("npm install --global=true left-pad", "npm", "", "npm-global-true"),
        ("pnpm add -g left-pad", "pnpm", "", "pnpm-global-short"),
        ("pnpm add -g=true left-pad", "pnpm", "", "pnpm-global-short-true"),
        ("yarn global add left-pad", "yarn", "", "yarn-global"),
        ("yarn --registry https://example.invalid global add left-pad", "yarn global", "example.invalid", "yarn-registry-global"),
        ("sudo npm i -g x", "npm", "", "sudo-npm-global"),
        ("doas pnpm add -g x", "pnpm", "", "doas-pnpm-global"),
        ("nice -n 5 npm i -g x", "npm", "", "nice-n-npm-global"),
        ("sudo -u bob npm i -g x", "npm", "", "sudo-user-npm-global"),
        ("sudo -u bob -- npm i -g x", "npm", "", "sudo-user-end-options-npm-global"),
        ("sudo --user=bob npm i -g x", "npm", "", "sudo-user-equals-npm-global"),
        ("sudo -ubob npm i -g x", "npm", "", "sudo-user-attached-npm-global"),
        ("sudo -Eu bob npm i -g x", "npm", "", "sudo-cluster-user-npm-global"),
        ("doas -u bob npm i -g x", "npm", "", "doas-user-npm-global"),
        ("nice --adjustment 5 npm i -g x", "npm", "", "nice-adjustment-npm-global"),
        ("nice --adjustment=5 npm i -g x", "npm", "", "nice-adjustment-equals-npm-global"),
        ("nice -5 npm i -g x", "npm", "", "nice-number-npm-global"),
        ("sudo -s npm i -g x", "npm", "", "sudo-shell-npm-global"),
        ("sudo -i 'npm i -g x'", "npm", "", "sudo-login-shell-npm-global"),
        ("sudo -s bash -c 'npm i -g x'", "npm", "", "sudo-shell-bash-script-npm-global"),
        ("doas -s sh -c 'npm i -g x'", "npm", "", "doas-shell-sh-script-npm-global"),
        ("sudo -i bash -c 'npm i -g x'", "npm", "", "sudo-login-bash-script-npm-global"),
    )
] + [
    pytest.param(command, "allowed", files, refused, token, "", id=case_id)
    for command, files, refused, token, case_id in (
        ("pnpm install", (("{home}/pnpm-workspace.yaml", "packages: []"),), True, "{home}/pnpm-workspace.yaml", "ancestor-pnpm-workspace"),
        ("npm install", (("{home}/pnpm-workspace.yaml", "packages: []"),), True, "{home}/pnpm-workspace.yaml", "ancestor-npm-pnpm-workspace"),
        ("npm install", (("{home}/package.json", '{"workspaces": []}'),), True, "{home}/package.json", "ancestor-npm-workspaces"),
        ("npm install", (("{home}/package.json", "[" * 200000),), True, "{home}/package.json|outside your walls", "ancestor-nested-package"),
        ("pnpm install", (("{home}/package.json", '{"workspaces": []}'),), True, "{home}/package.json", "ancestor-pnpm-workspaces"),
        ("npm install", (("{home}/package.json", "{}"),), False, "", "ancestor-plain-package"),
        ("npm --workspace {b} install", (), True, "{b}", "npm-workspace-before-outside"),
        ("npm --workspace {a} install", (), False, "", "npm-workspace-before-inside"),
        ("npm -w {b} install", (), True, "{b}", "npm-w-before-outside"),
        ("npm -w {a} install", (), False, "", "npm-w-before-inside"),
        ("npm install --workspace={b}", (), True, "{b}", "npm-workspace-equals-outside"),
        ("npm install --workspace={a}", (), False, "", "npm-workspace-equals-inside"),
        ("npm --workspace={b} install", (), True, "{b}", "npm-workspace-equals-before"),
        ("npm -w web install", (("{a}/package.json", '{"workspaces": ["web"]}'),), False, "", "npm-workspace-name"),
        ("pnpm --filter {b} install", (), True, "{b}", "pnpm-filter-before-outside"),
        ("pnpm --filter {a} install", (), False, "", "pnpm-filter-before-inside"),
        ("pnpm -F {b} install", (), True, "{b}", "pnpm-F-before-outside"),
        ("pnpm -F {a} install", (), False, "", "pnpm-F-before-inside"),
        ("pnpm --filter={b} install", (), True, "{b}", "pnpm-filter-equals-outside"),
        ("pnpm --filter={a} install", (), False, "", "pnpm-filter-equals-inside"),
        ("npm_config_prefix={b} npm install", (("{b}/package.json", "{}"),), True, "{b}|outside your walls", "npm-prefix-env-lower-outside"),
        ("NPM_CONFIG_PREFIX={b} npm install", (("{b}/package.json", "{}"),), True, "{b}|outside your walls", "npm-prefix-env-upper-outside"),
        ("npm_config_prefix={a} npm install", (), False, "", "npm-prefix-env-lower-inside"),
        ("NPM_CONFIG_PREFIX={a} npm install", (), False, "", "npm-prefix-env-upper-inside"),
        ("npm --location global install x", (), True, "npm", "npm-location-space"),
        ("yarn --cwd {b} install", (("{b}/package.json", "{}"),), True, "{b}|outside your walls", "yarn-cwd-outside"),
        ("yarn --cwd {a} install", (), False, "", "yarn-cwd-inside"),
        ("yarn --cwd={b} install", (("{b}/package.json", "{}"),), True, "{b}|outside your walls", "yarn-cwd-equals-outside"),
        ("yarn --cwd={a} install", (), False, "", "yarn-cwd-equals-inside"),
        ("npm run global", (), False, "", "npm-run-global"),
        ("yarn add global", (), False, "", "yarn-add-global"),
        ("corepack enable", (), True, "corepack", "corepack-enable"),
        ("corepack enable --install-directory {a}", (), False, "", "corepack-directory-inside"),
        ("corepack enable --install-directory={a}", (), False, "", "corepack-directory-equals-inside"),
        ("corepack enable --install-directory {b}", (), True, "{b}", "corepack-directory-outside"),
        ("corepack enable --install-directory={b}", (), True, "{b}", "corepack-directory-equals-outside"),
        ("corepack --install-directory {b} enable", (), True, "{b}", "corepack-directory-before-outside"),
        ("corepack --install-directory={a} enable", (), False, "", "corepack-directory-equals-before-inside"),
        ("npm install -gD x", (), True, "npm", "npm-combined-gD"),
        ("npm i -Dg x", (), True, "npm", "npm-combined-Dg"),
        ("npm_config_global=true npm install x", (), True, "npm", "npm-global-env-lower"),
        ("NPM_CONFIG_GLOBAL=true npm install x", (), True, "npm", "npm-global-env-upper"),
        ("npm_config_global=false npm install x", (), False, "", "npm-global-env-false"),
        ('npm_config_global=true bash -c "npm install x"', (), True, "npm", "global-env-bash"),
        ('npm_config_global=true sh -c "npm install x"', (), True, "npm", "global-env-sh"),
        ('npm_config_global=true eval "npm install x"', (), True, "npm", "global-env-eval"),
        ("npm_config_global=true env -C {a} npm install x", (), True, "npm", "global-env-before-env-C"),
        ("env -C {a} npm_config_global=true npm install x", (), True, "npm", "global-env-after-env-C"),
        ('NPM_CONFIG_PREFIX={b} env -S "npm install x"', (("{b}/package.json", "{}"),), True, "{b}|outside your walls", "prefix-env-before-env-S"),
        ("pnpm -w -g add left-pad", (), True, "pnpm", "pnpm-workspace-root-global"),
        ("pnpm -w -gD add x", (), True, "pnpm", "pnpm-workspace-root-combined-global"),
        ("pnpm -w add left-pad", (), False, "", "pnpm-workspace-root-local"),
        ("pnpm -w add -g left-pad", (), True, "`pnpm add`", "pnpm-workspace-root-global-subcommand"),
        ("yarn --frozen-lockfile add global", (), False, "", "yarn-frozen-add-global"),
        ("yarn --silent add global", (), False, "", "yarn-silent-add-global"),
        ("yarn --json add global", (), False, "", "yarn-json-add-global"),
        ("corepack --unknown /x enable", (), True, "corepack", "corepack-unknown-before-enable"),
        ("sudo -i npm install", (), True, "npm", "sudo-login-npm-local"),
        ("sudo -R /x npm install", (), True, "npm", "sudo-chroot-npm-local"),
        ("sudo -R /x -D {a} npm install", (), True, "npm", "sudo-chroot-chdir-inside-npm-local"),
        ("sudo -D {b} npm install", (("{b}/package.json", "{}"),), True, "{b}|outside your walls", "sudo-chdir-outside-npm-local"),
        ("sudo --chdir={b} npm install", (("{b}/package.json", "{}"),), True, "{b}|outside your walls", "sudo-chdir-equals-outside-npm-local"),
        ("sudo -D {a} npm install", (), False, "", "sudo-chdir-inside-npm-local"),
        ("sudo -D {b} env -C ../sub npm install", (("{wt}/packages/kits/AKit/sub/package.json", "{}"), ("{wt}/packages/kits/BKit/sub/package.json", "{}")), True, "{wt}/packages/kits/BKit/sub|outside your walls", "sudo-chdir-env-relative-outside"),
        ("env -C {b} env -C ../sub npm install", (("{wt}/packages/kits/AKit/sub/package.json", "{}"), ("{wt}/packages/kits/BKit/sub/package.json", "{}")), True, "{wt}/packages/kits/BKit/sub|outside your walls", "env-chdir-env-relative-outside"),
        ("sudo -D {a}/b -D ../../x npm install", (("{wt}/packages/kits/AKit/x/package.json", "{}"), ("{wt}/packages/kits/x/package.json", "{}")), True, "{wt}/packages/kits/x|outside your walls", "sudo-repeated-chdir-judged-last-relative-outside"),
        ("env -C {b} sudo -D ../sub npm install", (("{wt}/packages/kits/BKit/sub/package.json", "{}"),), True, "{wt}/packages/kits/BKit/sub|outside your walls", "env-chdir-sudo-relative-outside"),
    )
] + [
    pytest.param("npm_config_prefix={a} npm install", "outside-free",
                 (("{a}/package.json", "{}"),), True, "{root}|outside your walls", "",
                 id="npm-prefix-env-inside-cwd-outside"),
]


@pytest.fixture
def guard(monkeypatch, request):
    base = tempfile.TemporaryDirectory(prefix="zone-guard-", dir="/private/tmp")
    request.addfinalizer(base.cleanup)
    home = Path(base.name).resolve()
    scenario = request.node.callspec.params["scenario"]
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_json = team / "team/team.json"
    team_json.parent.mkdir(parents=True)
    team_json.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"}, "BKit": {"path": "packages/kits/BKit"},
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
        cwd = home / "empty"
    cwd.mkdir(parents=True, exist_ok=True)
    if root is not None:
        root.mkdir(parents=True, exist_ok=True)
        (root / "package.json").write_text("{}")
    if scenario == "no-root" and any(
        (p / marker).exists() for p in (cwd, *cwd.parents)
        for marker in ("package.json", "pnpm-workspace.yaml")
    ):
        pytest.skip("a project marker exists above the no-root fixture")
    paths = {"home": str(home), "wt": str(wt), "a": str(a), "b": str(b),
             "root": str(root), "outside": str(home / "devlop/outside/app")}
    for path, content in request.node.callspec.params["files"]:
        file = Path(path.format(**paths))
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            monkeypatch.delitem(sys.modules, name)
    decide = importlib.import_module("zone_guard.decide").decide
    yield decide, cwd, paths
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            sys.modules.pop(name, None)


@pytest.mark.parametrize("command,scenario,files,refused,token,absent", CASES)
def test_package_manager_project_root(guard, command, scenario, files, refused, token, absent):
    decide, cwd, paths = guard
    command = command.format(**{key: shlex.quote(value) for key, value in paths.items()})
    try:
        result = decide("Bash", {"command": command}, str(cwd))
    except RecursionError:
        result = None
    if refused:
        assert result is not None
        for part in filter(None, token.split("|")):
            assert part.format(**paths) in result
        if absent:
            assert absent not in result
    else:
        assert result is None

