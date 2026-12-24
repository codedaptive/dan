# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.folders.widen as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


def test_request_folder_target(ports, monkeypatch):
    team = SimpleNamespace(repo="repo", zones={"app": ["app"]})
    rec = {"zone": "app", "workspace": "rwt-w", "tree": "request-tree", "paths": ["app"], "zone_folder": "zone-folder"}
    monkeypatch.setattr(
        ports,
        "git",
        Mock(
            side_effect=lambda repo, *args, **kwargs: {
                (rec["tree"], "rev-parse", "HEAD"): SimpleNamespace(returncode=0, stdout="request-sha\n")
            }[(repo, *args)]
        ),
        raising=False,
    )
    file_list = Mock(return_value=["app/a.py", "lib/b.py"])
    ports.workflow.file_list = file_list
    monkeypatch.setattr(ports, "zone_folder_paths", Mock(return_value=["app", "app/a.py", "gone", ".", "lib/"]))
    monkeypatch.setattr(subject, "generated_targets", Mock(return_value=["generated.py"]))
    assert subject.request_folder_target(ports, team, rec) == ["app", "app/a.py", ".", "lib/", "generated.py"]
    ports.zone_folder_paths.assert_called_once_with(
        team, "app", ["app"], at="request-sha"
    )
    file_list.assert_called_once_with("repo", "request-sha")


def test_request_folder_target_holds_crate_inputs(ports, monkeypatch):
    tracked = ["Cargo.toml", "Cargo.lock", "crates/a/Cargo.toml", "crates/a/src/lib.rs",
               "crates/a/tests/t.rs", "crates/a/docs/x.md"]
    team = SimpleNamespace(repo="repo", zones={"app": ["crates/a/docs", "crates/a/tests"]},
                           m={"lanes": [{"name": "app", "path": "app"}]}, c=lambda key, default: default)
    rec = {"zone": "app", "workspace": "rwt-w", "tree": "request-tree", "paths": ["crates/a/docs/x.md"]}
    monkeypatch.setattr(ports, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="request-sha\n")),
                        raising=False)
    ports.workflow.file_list = Mock(return_value=tracked)
    monkeypatch.setattr(ports, "history", SimpleNamespace(file_list=Mock(return_value=tracked)), raising=False)
    monkeypatch.setattr(ports, "git_history", SimpleNamespace(blob=Mock(return_value=b"")), raising=False)
    monkeypatch.delattr(ports, "zone_folder_paths", raising=False)
    monkeypatch.setattr(subject, "generated_targets", Mock(return_value=[]))
    assert subject.request_folder_target(ports, team, rec) == [
        "crates/a/docs/x.md", "crates/a/tests", "crates/a/src", "crates/a/Cargo.toml", "Cargo.toml", "Cargo.lock",
    ]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'git', 'zone_folder_paths')
