# codechi:test zut
import errno
import re
from types import SimpleNamespace

import pytest

from dan.cli.director_report import director_report

NOT_DIRECTOR = "Only the current team's Director can save a report"
BAD_REPORT = "Use reports, a new Markdown basename ending in .md and a nonempty report"


@pytest.fixture
def case(tmp_path):
    reports = tmp_path / "design/Director-Test/ledger/reports"
    reports.mkdir(parents=True)
    row = {"name": "Director-Test", "agent": "director"}
    manifest = tmp_path / "team.toml"
    team = SimpleNamespace(manifest=manifest, session=lambda name: name == "Director-Test",
                           data=SimpleNamespace(root=tmp_path, manifest={"assistants": [row]}))
    env = {"CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": "Director-Test"}
    args = {"sender": "Director-Test", "channel": "reports", "to": "today.md", "text": "# Today\n\n✓"}
    return SimpleNamespace(reports=reports, row=row, env=env, args=args, save=lambda: director_report(
        team, SimpleNamespace(**args), env, args["text"]))


def test_director_report_saves_new_file_only(case):
    dest = case.reports / "today.md"
    assert case.save() == dest
    assert dest.stat().st_mode & 0o777 == 0o600
    case.args["text"] = "second"
    with pytest.raises(FileExistsError):
        case.save()
    assert dest.read_text() == "# Today\n\n✓"


@pytest.mark.parametrize("part, key, value, refusal", [
    pytest.param("env", "CODETEAM_MANIFEST", "/other.toml", NOT_DIRECTOR, id="manifest"),
    pytest.param("env", "CODETEAM_SESSION", "Other", NOT_DIRECTOR, id="session"),
    pytest.param("row", "agent", "designer", NOT_DIRECTOR, id="not-director"),
    pytest.param("row", "external", True, NOT_DIRECTOR, id="external"),
    pytest.param("args", "channel", "general", BAD_REPORT, id="channel"),
    pytest.param("args", "to", "../escape.md", BAD_REPORT, id="traversal"),
    pytest.param("args", "to", "other.py", BAD_REPORT, id="extension"),
    pytest.param("args", "to", lambda tmp: str(tmp / "abs.md"), BAD_REPORT, id="absolute"),
    pytest.param("args", "text", "", BAD_REPORT, id="empty"),
    pytest.param("args", "text", " \n\t", BAD_REPORT, id="whitespace"),
])
def test_director_report_refuses(tmp_path, case, part, key, value, refusal):
    getattr(case, part)[key] = value(tmp_path) if callable(value) else value
    with pytest.raises(SystemExit, match=f"^{re.escape(refusal)}$"):
        case.save()
    assert list(case.reports.iterdir()) == []
    assert not (case.reports.parent / "escape.md").exists()
    assert not (tmp_path / "abs.md").exists()


@pytest.mark.parametrize("folder", ["design", "design/Director-Test/ledger", "design/Director-Test/ledger/reports"])
def test_director_report_refuses_symlinked_folder(tmp_path, case, folder):
    real = tmp_path / "real"
    (tmp_path / folder).rename(real)
    (tmp_path / folder).symlink_to(real, target_is_directory=True)
    assert case.reports.is_dir()
    with pytest.raises(OSError) as refused:
        case.save()
    assert refused.value.errno in (errno.ELOOP, errno.ENOTDIR)
    assert list(case.reports.iterdir()) == []
