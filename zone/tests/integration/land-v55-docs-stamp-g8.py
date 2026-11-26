"""G8 stamps on real jj integration and their next publication."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

setup = importlib.import_module("land-v55-sets-setup")
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark


class Sandbox(setup.helpers.TeamSandbox):
    def run(self, argv, *, cwd=None, expected=0):
        result = subprocess.run([str(arg) for arg in argv], cwd=cwd or self.repo, env=self.env,
                                capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
        assert result.returncode == expected, f"{argv}: {result.returncode}\n{result.stdout}{result.stderr}"
        return result

    def land(self, *args, expected=0):
        return self.run([setup.helpers.LAND, self.manifest, *args], expected=expected)


@pytest.fixture
def box(tmp_path, repository_seed):
    box = Sandbox(tmp_path, repository_seed)
    for zone, version in (("app", "8.0.0"), ("lib", "1.2.0")):
        (box.repo / zone / f"{zone.upper()}_SPEC.md").write_text(f"---\nversion: {version}\n---\n# {zone}\n")
    box.git("add", ".")
    box.git("commit", "-qm", "governed documents")
    for branch in ("integration", "landing"):
        box.git("branch", "-f", branch, "main")
    box.git("push", "origin", "main")
    box.seed = box.git("rev-parse", "main").stdout.strip()
    box.manifest.write_text(box.manifest.read_text() + '\n[land.docs]\nenabled = true\n')
    return box


def prepare(box, zone, name, level="patch"):
    box.land("wo-cut", zone, name)
    tree = box.team / "wo" / zone / name
    doc = tree / zone / f"{zone.upper()}_SPEC.md"
    doc.write_text(doc.read_text() + f"{name}\n")
    (tree / zone / f"{name}.py").write_text(f"VALUE = {name!r}\n")
    if level is None:
        (tree / zone / f"{name}.rs").write_text(f"pub fn {name}() {{}}\n")
    message = name if level is None else f"{name}\n\nDoc-Level: {level}"
    box.jj("commit", "-m", message, cwd=tree)
    box.land("join", name)
    _, change, commit = box.land("squash", zone, "-m", message).stdout.split()
    box.land("approve", change, commit)
    return change


def publish(box, change):
    box.land("land-change", change)
    box.land("land-verdict", "pass")


def stamp(box):
    base = box.commit_id("main")
    parents = box.git("rev-list", "--parents", "-n", "1", "integration").stdout.split()
    assert len(parents) == 3, "integration tip must be the stamp merge"
    assert parents[1] == base
    commit = parents[2]
    description = box.git("show", "-s", "--format=%B", commit).stdout.splitlines()
    assert description[0].startswith("docs:")
    assert "Made-By: codeteam-land" in description
    return base, commit


@pytest.mark.parametrize("case", ["major", "catch-up", "failure", "batch", "reset", "api"])
def test_land_verdict_docs_stamp(box, case):
    if case == "catch-up":
        box.manifest.write_text(box.manifest.read_text().replace("enabled = true", "enabled = false"))
        changes = []
        for n in range(3):
            change = prepare(box, "app", f"old{n}")
            publish(box, change)
            changes.append(change)
        box.manifest.write_text(box.manifest.read_text().replace("enabled = false", "enabled = true"))
        changes.append(prepare(box, "app", "new"))
        publish(box, changes[-1])
    elif case == "batch":
        changes = [prepare(box, "app", "batchapp"), prepare(box, "lib", "batchlib")]
        box.land("land-change", "--all")
        box.land("land-verdict", "pass")
    else:
        if case == "failure":
            box.manifest.write_text(box.manifest.read_text() + 'after = "exit 1"\n')
        old_base = box.commit_id("main") if (box.repo / ".jj").exists() else box.seed
        level = None if case == "api" else "major" if case in ("major", "reset") else "patch"
        changes = [prepare(box, "app", "first", level)]
        publish(box, changes[0])
        if case == "failure":
            assert box.commit_id("main") != old_base
            rows = [json.loads(line) for line in (box.land_dir / "v55-published.jsonl").read_text().splitlines()]
            assert changes[0] in [row["change_id"] for row in rows]
            log = box.land_dir / "landed.log"
            assert log.exists() and any("docs_stamp_error" in json.loads(line) for line in log.read_text().splitlines())
            assert any("[land.docs] after" in str(json.loads(line).get("docs_stamp_error", ""))
                       for line in log.read_text().splitlines())
            assert box.commit_id("integration") == box.commit_id("main")
            box.manifest.write_text(box.manifest.read_text().replace('after = "exit 1"\n', ""))
            changes.append(prepare(box, "app", "retry"))
            publish(box, changes[-1])
        elif case == "reset":
            _, first_stamp = stamp(box)
            first_log = box.git("show", f"{first_stamp}:app/APP_CHANGELOG.md").stdout
            failed = prepare(box, "lib", "failed")
            box.land("land-change", failed)
            box.land("land-verdict", "fail", "--failure", "lib/LIB_SPEC.md:5 failure")
            assert box.commit_id("integration") == box.commit_id("main")
            changes.append(prepare(box, "app", "afterreset"))
            publish(box, changes[-1])

    base, cut = stamp(box)
    assert cut not in box.git("rev-list", "main").stdout.splitlines()
    descriptions = box.git("log", "--format=%B%x00", "main..integration").stdout.split("\0")
    assert sum("Made-By: codeteam-land" in text.splitlines() for text in descriptions) == 1
    if case == "batch":
        for zone, change in zip(("app", "lib"), changes):
            changelog = box.git("show", f"{cut}:{zone}/{zone.upper()}_CHANGELOG.md").stdout
            assert any(line.startswith(f"- {change}:") for line in changelog.splitlines())
    else:
        version = "9.0.0" if case in ("major", "reset") else "8.1.0" if case == "api" else "8.0.1"
        doc = box.git("show", f"{cut}:app/APP_SPEC.md").stdout
        changelog = box.git("show", f"{cut}:app/APP_CHANGELOG.md").stdout
        assert f"version: {version}" in doc.splitlines()
        assert f"## {version} -- " in changelog
        for change in changes:
            assert any(line.startswith(f"- {change}:") for line in changelog.splitlines())
        if case == "reset":
            assert all(line in changelog.splitlines() for line in first_log.splitlines() if line.startswith("- "))
    if case == "major":
        assert set(box.git("diff-tree", "--no-commit-id", "--name-only", "-r", cut).stdout.splitlines()) == {
            "app/APP_SPEC.md", "app/APP_CHANGELOG.md"}
        next_change = prepare(box, "app", "next")
        publish(box, next_change)
        assert cut in box.git("rev-list", "main").stdout.splitlines()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
