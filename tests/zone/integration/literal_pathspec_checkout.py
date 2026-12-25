import os
import subprocess

import pytest

GIT_ENV = {
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
}


@pytest.fixture
def literal_pathspec_checkout(tmp_path, monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.delenv("ZONE_HASH_IGNORE", raising=False)
    for name, value in GIT_ENV.items():
        monkeypatch.setenv(name, value)
    checkout = tmp_path / "literal-pathspec"
    checkout.mkdir()
    monkeypatch.chdir(checkout)
    (checkout / "Package.resolved").write_text("committed\n", encoding="utf-8")
    (checkout / "other.txt").write_text("other\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "."), ("commit", "-qm", "fixture")):
        subprocess.run(["git", *args], check=True, capture_output=True, timeout=20)
    head_tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True, timeout=20).strip()
    return checkout, head_tree
