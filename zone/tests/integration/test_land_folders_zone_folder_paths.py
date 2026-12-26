# codechi:test zit
import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest
from dan.landing.folders import paths as sparse
from dan.program.wujiflow import workflow


def _ports():
    history = workflow()
    return SimpleNamespace(history=history, git_history=history.git)


@pytest.mark.parametrize("files,owns,own,expected", [
    pytest.param(
        {
            "Cargo.toml": '[workspace]\nmembers = ["crates/a", "tools/*"]\nexclude = ["tools/skip"]\nresolver = "2"\n',
            "Cargo.lock": "version = 3\n",
            "Makefile": "all:\n",
            "crates/a/Cargo.toml": '[package]\nname = "a"\nversion = "0.1.0"\nedition = "2021"\n',
            "crates/a/src/lib.rs": "pub fn a() {}\n",
            "tools/b/Cargo.toml": '[package]\nname = "b"\nversion = "0.1.0"\nedition = "2021"\n',
            "tools/b/src/main.rs": "fn main() {}\n",
            "tools/skip/Cargo.toml": '[package]\nname = "skip"\nversion = "0.1.0"\nedition = "2021"\n',
            "tools/skip/src/lib.rs": "pub fn skip() {}\n",
            "docs/x.md": "Documentation\n",
        },
        ["Makefile"], ["Makefile"],
        {"Makefile", "Cargo.toml", "Cargo.lock", "crates/a/Cargo.toml", "crates/a/src",
         "tools/b/Cargo.toml", "tools/b/src"},
        id="makefile-cut-holds-workspace-members",
    ),
])
def test_zone_folder_paths(tmp_path, files, owns, own, expected):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    for args in (("init", "-q"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-qm", "fixture")):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    team = SimpleNamespace(repo=tmp_path, m={"lanes": [{"name": "app", "path": "app"}]},
                           zones={"app": owns}, c=lambda key, default: default)
    paths = sparse.zone_folder_paths(_ports(), team, "app", own, at="HEAD")
    assert len(paths) == len(set(paths))
    assert set(paths) == expected

    cargo = shutil.which("cargo")
    if cargo is None:
        pytest.skip("cargo is not available on PATH")
    cut = tmp_path / "cut"
    cut.mkdir()
    archive = subprocess.run(["git", "archive", "HEAD", "--", *paths], cwd=tmp_path,
                             check=True, capture_output=True)
    subprocess.run(["tar", "-x", "-C", str(cut)], input=archive.stdout, check=True, capture_output=True)
    metadata = subprocess.run([cargo, "metadata", "--no-deps", "--offline", "--format-version", "1"],
                              cwd=cut, capture_output=True, text=True)
    assert metadata.returncode == 0, metadata.stderr
    assert {package["name"] for package in json.loads(metadata.stdout)["packages"]} == {"a", "b"}
