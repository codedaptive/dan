import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.savings_team import savings_team
from conftest import integration_module  # noqa: E402


def test_whole_path_parts_do_not_confuse_team_names():
    roots = [("codeteam", "/x/team-codeteam"), ("codeteam-jj", "/x/team-codeteam-jj")]
    assert savings_team("/x/team-codeteam-jj/a", roots) == "codeteam-jj"
    assert savings_team("/x/team-codeteam-jj/a", roots[:1]) == "other"


def test_longest_normalized_root_wins_when_inner_root_is_listed_first():
    assert savings_team("/x/team/sub/../sub/a", [("inner", "/x/team/sub/"), ("outer", "/x/team")]) == "inner"


@integration_module
def test_symlink_and_dotdot_are_placed_by_path_text(tmp_path):
    alpha, beta = tmp_path / "alpha", tmp_path / "beta"
    alpha.mkdir()
    (beta / "child").mkdir(parents=True)
    (alpha / "link").symlink_to(beta / "child", target_is_directory=True)
    roots = [("alpha", str(alpha)), ("beta", str(beta))]
    assert savings_team(str(alpha / "link" / "work"), roots) == "alpha"
    assert savings_team(str(alpha / "link" / ".." / "work"), roots) == "alpha"


def test_deepest_root_wins_in_either_order():
    outer = ("outer", "/x/a")
    inner = ("inner", "/x/a/nested")
    assert savings_team("/x/a/nested/file", [outer, inner]) == "inner"
    assert savings_team("/x/a/nested/file", [inner, outer]) == "inner"


def test_equal_root_matches_and_unmatched_folder_is_other():
    assert savings_team("/x/team/.", [("team", "/x/team/")]) == "team"
    assert savings_team("/elsewhere", [("team", "/x/team")]) == "other"
