# codechi:test zit
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from dan.cli.director_report import director_report


@pytest.mark.parametrize("case,name,error", [
    pytest.param("folder", "today.md", None, id="existing-folder"),
    pytest.param("missing", "today.md", None, id="create-ledger-and-reports"),
    pytest.param("existing", "today.md", FileExistsError, id="existing-file"),
    pytest.param("session", "today.md", SystemExit, id="session-mismatch"),
    pytest.param("manifest", "today.md", SystemExit, id="manifest-mismatch"),
    pytest.param("bad", "../escape.md", SystemExit, id="parent-path"),
    pytest.param("bad", "other.py", SystemExit, id="wrong-extension"),
    pytest.param("bad", "/tmp/report.md", SystemExit, id="absolute-path"),
    pytest.param("link", "today.md", OSError, id="symlinked-reports"),
])
def test_director_report(tmp_path, case, name, error):
    manifest = tmp_path / "team.toml"
    data = SimpleNamespace(root=tmp_path, manifest={"assistants": [{"agent": "director", "name": "Director-Test"}]})
    team = SimpleNamespace(data=data, manifest=manifest, session=lambda key: key == "Director-Test")
    env = {"CODETEAM_SESSION": "Director-Test", "CODETEAM_MANIFEST": str(manifest)}
    args = SimpleNamespace(sender="Director-Test", channel="reports", to=name)
    reports = tmp_path / "design" / "Director-Test" / "ledger" / "reports"
    if case == "missing":
        reports.parent.parent.mkdir(parents=True)
    else:
        reports.mkdir(parents=True)
    if case == "existing":
        (reports / "today.md").write_text("original", encoding="utf-8")
    if case == "session":
        env["CODETEAM_SESSION"] = "Someone-Else"
    if case == "manifest":
        env["CODETEAM_MANIFEST"] = str(tmp_path / "other.toml")
    if case == "link":
        reports.rmdir()
        reports.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(error) if error else nullcontext():
        result = director_report(team, args, env, "# Today\n\n✓")
    if error is None:
        assert result == reports / "today.md"
        assert result.read_text(encoding="utf-8") == "# Today\n\n✓"
    if case == "existing":
        assert (reports / "today.md").read_text(encoding="utf-8") == "original"
    if case == "link":
        assert not (tmp_path / "today.md").exists()
