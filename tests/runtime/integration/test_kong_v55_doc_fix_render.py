import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def role_team(codeteam, tmp_path, monkeypatch):
    monkeypatch.setattr(codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(codeteam, "relink_claude", lambda t, lanes: None)
    root = Path("/fixture/team")
    return SimpleNamespace(
        m={"land": {"enabled": True, "v55": True}}, home=tmp_path, root=root, repo=root,
        manifest=Path("/fixture/team.toml"), product="example", title="Example", base="main",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push", rulings=root / "rulings.md",
        target="main", backup=False, batch=0, local_only=False,
        assistants={"Kong": {"role": "kong"}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [],
        assistant_link_channel=lambda name, other: root / name / other,
        tier_of=lambda name: None, staff=lambda: ["orc", "Kong"],
    )


@pytest.fixture
def kong_text(codeteam, role_team):
    codeteam.render_roles(role_team, {"lanes": {}})
    return (role_team.home / "roles" / "Kong.md").read_text()


@pytest.fixture
def zone_text(codeteam, role_team, monkeypatch):
    return render_zone(codeteam, role_team, monkeypatch)


def render_zone(codeteam, role_team, monkeypatch):
    role_team.lane_channel = lambda name: role_team.root / name / "channel"
    role_team.lane_class_of = lambda name: ("", "", "coder")
    role_team.unit_wt = lambda name, feature: role_team.root / name / feature
    role_team.prefix = "example-"
    monkeypatch.setattr(codeteam, "lane_wt", lambda t, name, rec: t.root / name)
    monkeypatch.setattr(codeteam, "lane_cwd", lambda t, name, rec: t.root / name)
    monkeypatch.setattr(codeteam, "lane_branch", lambda t, name, rec: t.prefix + name)
    monkeypatch.setattr(codeteam, "branch_rows", lambda t, lane_branch="Lane branches": "")
    monkeypatch.setattr(codeteam, "coord_name", lambda name: "Simms")
    codeteam.render_roles(role_team, {
        "lanes": {"cli": {"role": "zone", "path": ".", "job": "", "guide": "/fixture/guide.md"}}
    })
    return (role_team.home / "roles" / "cli.md").read_text()


@pytest.mark.parametrize(
    "required",
    [
        "Kong sends only code findings back",
        "Kong fixes doc and comment findings and moves misfiled tests himself",
        "keeps its change ID",
        "waits until none of your request folders is open",
        "12c82fd6",
    ],
)
def test_v55_zone_kong_findings_text(zone_text, required):
    assert required in zone_text


def test_v55_zone_does_not_send_all_kong_findings_back(zone_text):
    assert "Kong sends findings back with" not in zone_text


def test_v55_zone_has_no_unrendered_placeholders(zone_text):
    assert "{{" not in zone_text
    assert "}}" not in zone_text


@pytest.mark.parametrize(
    "required",
    [
        "A comment-only request does not go through the crew",
        "including a fix-forward for a comment or doc finding",
        "a directive comment (a lint allow, a type-checker or formatter pragma, a shebang) is code",
        "is not comment-only, since its words govern work",
        "one comment-integrity run makes the edit in its request folder, and you commit the change yourself, in that request folder",
        "It goes up the normal v5.5 road (SPEC v5.5 §4 step 5)",
        "`doc-fix` is Kong's own, for his findings only: never use it for a comment-only request.",
        "the lead's Kong check (`spec-guard-check`) does not run",
        "G1 and G2 do not run, nor G1 again at the join",
        "A comment-integrity FAIL, a join conflict, or a G4 failure traced to the change makes it an ordinary request",
        "Kong's G5 review of the zone's squash still reads it like any other change",
        "The zone's squash skips G7 only when every change in it is comment or doc only",
        "folded into a squash that holds code, it goes through G7",
        "2. **G1, G2:** none for a comment-only request (above).",
    ],
)
def test_v55_zone_comment_only_route_text(zone_text, required):
    assert required in zone_text


def test_v55_zone_comment_only_route_coordinator_commits_and_doc_fix_is_kongs(zone_text):
    paragraph = next(
        line for line in zone_text.splitlines() if "A comment-only request does not go through the crew" in line
    )
    assert "you commit the change yourself, in that request folder" in paragraph
    assert "goes up as SPEC v5.5 §4 step 5 says" not in paragraph
    assert paragraph.count("doc-fix") == 1
    sentences = [s for s in paragraph.split(". ") if "doc-fix" in s]
    assert len(sentences) == 1
    assert sentences[0].startswith("`doc-fix` is Kong's own, for his findings only")


def test_v55_zone_comment_only_route_in_step_one(zone_text):
    assert (
        zone_text.index("Leads run side by side only on disjoint file sets.")
        < zone_text.index("A comment-only request does not go through the crew")
        < zone_text.index("2. **G1, G2:**")
    )


@pytest.mark.parametrize(
    "required",
    [
        "comment-integrity subagent",
        "test-mover helper",
        "first review is the whole review",
        "The graders that checked your draft run in the lead's Kong check, before the work reaches you.",
        "one full list",
        "When the review also has doc, comment or misfiled-test findings, send the code findings alone and fix the others in the same review (step 6).",
        "A small-files breach in new or changed code is never sent back and holds nothing, also in a review that sends code findings back: you never edit code yourself, so once the squash is published, record it as a fix-forward to the owning zone with",
        'finding <change> --zone <zone> --where <file> --severity <1-3> --kind convention --what "small-files rule <n>: <what>"',
        "a doc test, a Python docstring, a compiled snippet",
        "changing no assertion",
        "Only the moved tests run again",
        "a moved test that fails is a code finding",
        "made as an RWT is",
        "jj squash --from <fix> --into <squash>",
        "jj workspace remove",
        "keeps its change ID",
        "until none of the zone's request folders is open",
        "no send-back, no second full review and no rebuild",
        "jj interdiff",
        "misfiled-test findings",
        "Doc, comment and misfiled-test findings that you fix in the same review never send work back and are never held for a later re-review.",
        "Record each finding you fix as fixed by you, or as gone when a rework removed its lines.",
        "12c82fd6",
        "Your comment-integrity subagent fixes doc and comment findings in the same review. The comment-only test runs where the fix is made, on the fix alone. A finding whose fix does not pass it (a doc test, a Python docstring, a compiled snippet) is a code finding: send it back (step 5).",
        "before you record your approval",
        "the commit you reviewed and your fix",
        "exactly your recorded fix",
        "before Nagatha takes it",
        "approve <change> <reviewed> --with-fix <fix>",
    ],
)
def test_v55_kong_doc_fix_text(kong_text, required):
    assert required in kong_text


def test_v55_kong_review_names_no_finding_graders(kong_text):
    assert "finding grader" not in kong_text.lower().replace("-", " ")


def test_v55_kong_small_files_not_same_review_fix(kong_text):
    sentences = [s.strip() for s in kong_text.split(". ") if "small-files" in s.lower()]
    assert len(sentences) == 1
    assert sentences[0].startswith("A small-files breach in new or changed code is never sent back and holds nothing")


@pytest.mark.parametrize("obsolete", ["f29fc253", "df918012", "9ca6b4a5", "S-61", "S-62", "S-63", "S-64"])
def test_v55_kong_omits_replaced_rulings(kong_text, obsolete):
    assert obsolete not in kong_text


def test_v55_kong_does_not_approve_after_fold(kong_text):
    approval = "the commit you reviewed and your fix"
    fold = "jj squash --from <fix> --into <squash>"
    assert kong_text.count(approval) == 1
    assert kong_text.count(fold) == 1
    assert kong_text.index(approval) < kong_text.index(fold)
    command = "approve <change> <reviewed> --with-fix <fix>"
    assert command in kong_text
    assert kong_text.index(command) < kong_text.index(fold)
    assert "approve the squash at its new commit" not in kong_text
    assert "then approve at the new commit" not in kong_text


def test_v55_kong_with_fix_command_in_table(kong_text):
    prefix = "| First review | `"
    assert prefix in kong_text
    show_row = kong_text.split(prefix, 1)[1].split("`", 1)[0]
    assert show_row.endswith(" show <change>")
    land = show_row.removesuffix(" show <change>")
    assert f"| `{land} approve <change> <reviewed> --with-fix <fix>` |" in kong_text


def test_v55_kong_moved_squash_with_fix_approval(kong_text):
    heading = "### A squash moved by a publish"
    assert heading in kong_text
    section = kong_text.split(heading, 1)[1]
    assert "###" in section
    assert "approve <change> <reviewed> --with-fix <fix>" in section.split("###", 1)[0]


def test_v55_kong_has_no_unrendered_placeholders(kong_text):
    assert "{{" not in kong_text
    assert "}}" not in kong_text


def test_v54_kong_renders_legacy_landing_template(codeteam, role_team):
    role_team.m = {"land": {"enabled": True}}
    codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / "Kong.md").read_text()
    assert "Stage 3: review before landing" in text
    assert "comment-integrity subagent" not in text
    assert "Except a spec or rule finding (below), a comment, doc or test-group finding is not recorded" in text
    assert (
        "a test moved into the unit group, a role text under `roles/`, which the code reads); record that as a code "
        "finding (D574, D576): it goes back." in text
    )
    assert (
        "doc-fix also refuses a spec or rule `.md` file under `docs/design/` or `rules/`, but a finding in one does "
        "not send the work order back: revert your own edit to that file, run "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix <wo> -m <message>` again for your other fixes, "
        "and record the finding with "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml finding` after the work order lands, as a fix-forward "
        "for the file's owner." in text
    )
    assert "after publish" not in text
    assert "or a spec or rule `.md` file under `docs/design/` or `rules/`); record that as a code finding" not in text
    assert "{{" not in text


def test_v5_zone_doc_fix_refuses_role_and_spec_text(codeteam, role_team, monkeypatch):
    role_team.m = {"land": {"enabled": True}}
    text = render_zone(codeteam, role_team, monkeypatch)
    assert "Except a spec or rule finding (below), Kong fixes comment, doc and test-group findings himself" in text
    assert (
        "doc-fix refuses what is code (a docstring, a doc test, a directive comment, a test moved into the unit "
        "group, a role text under `roles/`, which the code reads): Kong records a finding in one of those as a code "
        "finding, and it comes back to you." in text
    )
    assert (
        "doc-fix also refuses a spec or rule `.md` file under `docs/design/` or `rules/`, but a finding in one does "
        "not send the work order back: Kong reverts his own edit to that file, runs "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix` again for his other fixes, and records the "
        "finding with "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml finding` after the work order lands, as a fix-forward "
        "for the file's owner." in text
    )
    assert "after publish" not in text
    assert (
        "or a spec or rule `.md` file under `docs/design/` or `rules/`): Kong records a finding in one of those as a "
        "code finding" not in text
    )
    assert "{{" not in text


def test_v5_zone_fixes_replace_list_row(codeteam, role_team, monkeypatch):
    role_team.m = {"land": {"enabled": True}}
    text = render_zone(codeteam, role_team, monkeypatch)
    assert (
        "| Queue a fix-forward | `/fixture/tools/bin/codeteam-land /fixture/team.toml land <wo> --fixes <finding-id>`: "
        "this land's `--fixes` replaces the work order's whole fixes list (its findings and slow-tests follow-ups), "
        "and every `--with` member takes that list; "
        "a land without `--fixes` keeps the list; "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml wo-tag <wo> --fixes <finding-id>` still adds to it |"
        in text
    )
    assert "{{" not in text
    assert "}}" not in text


def test_v55_zone_squash_fixes_adds_row(zone_text):
    row = (
        "| A squash that fixes findings | `/fixture/tools/bin/codeteam-land /fixture/team.toml squash cli --fixes "
        "<finding id or slow#N> [--fixes <...>] [-m <message>]` (`--fixes` repeats, one per finding or slow-tests "
        "follow-up, and adds to the list the change already carries; a rework keeps that list; exit 1: not open, "
        "nothing moved; an id is closed only when the squash publishes, printing `closed <id> (fixed by <change ID>)`) |"
    )
    assert row in zone_text
    assert "{{" not in zone_text
    assert "}}" not in zone_text
