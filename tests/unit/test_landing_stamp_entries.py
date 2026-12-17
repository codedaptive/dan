# codechi:test zit
"""A new changelog line can come from the guard ledger or from a published subject."""
import pytest

from dan.fakes.git import FakeGit
from dan.landing.docs_pass.changelogs import stamp_entry, write_stamp_changelogs
from dan.landing.docs_pass.citations import PublicDocs, public_docs
from dan.landing.docs_pass.targets import stamp_sources
from dan.testing.landing_review import review_case

PUBLISHED = PublicDocs(frozenset({"manual"}), frozenset({"START.md"}))


@pytest.fixture
def projected(shared_files):
    team, ports = review_case(shared_files)
    tree = team.root / "landing"
    manifest = tree / "scripts/repo_sync/community-projection.json"
    shared_files.ensure_folder(manifest.parent)
    shared_files.write_text(manifest, '{"publishDocsFolders": ["manual"]}')
    ports.git_index = FakeGit(ports.clock)
    ports.git_index.init(str(tree))
    return team, ports, tree


def test_projection_uses_tracked_top_level_files(projected):
    _, ports, tree = projected
    index = ports.git_index
    files = index.working(str(tree)).files
    files["docs/_public_static/START.md"] = b""
    files["docs/_public_static/nested/MORE.md"] = b""
    index.stage(str(tree))
    files["docs/_public_static/DRAFT.md"] = b""
    assert public_docs(ports, tree) == PUBLISHED


@pytest.mark.parametrize("subject,expected", [
    ("explain `docs/TESTING.md`", "explain `TESTING`"),
    ("see docs/manual/TESTING.md and docs/START.md", "see docs/manual/TESTING.md and docs/START.md"),
    ("docs/a/one.md, docs/b/two.v2.md.", "one, two.v2."),
    ("docs/manual/../secret.md and docs/manual/AGENTS.md", "secret and AGENTS"),
    ("docs/ and src/run.py, my-docs/TESTING.md", "docs/ and src/run.py, my-docs/TESTING.md"),
    ("under `docs/`, see docs/`TESTING.md`", "under `docs/`, see `TESTING.md`"),
])
def test_subject_cites_only_private_docs_by_name(shared_files, subject, expected):
    _, ports = review_case(shared_files)
    row = {"wo": "change", "entry": subject}
    assert stamp_entry(ports, None, row, PUBLISHED) == f"- change: {expected}"
    assert row["entry"] == subject


def test_without_projection_subject_is_verbatim(shared_files):
    team, ports = review_case(shared_files)
    row = {"wo": "change", "entry": "see docs/TESTING.md"}
    assert stamp_entry(ports, None, row, public_docs(ports, team.repo)) == "- change: see docs/TESTING.md"


def test_stamp_preserves_history_and_ledger_text(projected):
    team, ports, tree = projected
    path = tree / "A_CHANGELOG.md"
    old = "# A changelog\n\n- old: docs/TESTING.md\n"
    ports.files.write_text(path, old)
    ledger = team.root / "ledger"
    team.cfg["guard_ledger"] = str(ledger)
    ports.files.ensure_folder(ledger / "changelog")
    ports.files.write_text(ledger / "changelog/hand.md", "- hand: docs/TESTING.md\n")
    rows = [{"time": 1, "wo": "hand", "entry": "ignored"},
            {"time": 2, "wo": "new", "entry": "docs/TESTING.md and docs/manual/TESTING.md"}]
    logs = {path.name: {"version": (1, 0, 1), "moved": [], "wos": rows}}
    write_stamp_changelogs(ports, team, tree, logs)
    text = ports.files.read_text(path)
    assert text.startswith(old + "\n## 1.0.1 -- ")
    assert text.endswith("\n- hand: docs/TESTING.md\n- new: TESTING and docs/manual/TESTING.md\n")


def test_sources_identify_each_entry(shared_files):
    team, ports = review_case(shared_files)
    team.cfg["guard_ledger"] = str(team.root)
    path = team.root / "changelog/hand.md"
    shared_files.ensure_folder(path.parent)
    shared_files.write_text(path, "handwritten")
    rows = [{"time": 1, "wo": "hand"}, {"time": 2, "wo": "new"}]
    note = stamp_sources(ports, team, {"A_CHANGELOG.md": {"wos": rows, "moved": []}})
    assert f"hand ({path}), new (its first commit subject)" in note
