import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.savings_team import savings_team

CODETEAM_ROOTS = [("codeteam", "/x/team-codeteam"), ("codeteam-jj", "/x/team-codeteam-jj")]
OUTER, INNER = ("outer", "/x/a"), ("inner", "/x/a/nested")


@pytest.mark.parametrize(("folder", "roots", "want"), [
    pytest.param("/x/team-codeteam-jj/a", CODETEAM_ROOTS, "codeteam-jj", id="whole_path_parts_not_name_prefixes"),
    pytest.param("/x/team-codeteam-jj/a", CODETEAM_ROOTS[:1], "other", id="a_name_prefix_alone_is_other"),
    pytest.param("/x/team/sub/../sub/a", [("inner", "/x/team/sub/"), ("outer", "/x/team")], "inner",
                 id="longest_normalized_root_wins_listed_first"),
    pytest.param("/x/a/nested/file", [OUTER, INNER], "inner", id="deepest_root_wins_outer_first"),
    pytest.param("/x/a/nested/file", [INNER, OUTER], "inner", id="deepest_root_wins_inner_first"),
    pytest.param("/x/team/.", [("team", "/x/team/")], "team", id="equal_root_matches"),
    pytest.param("/elsewhere", [("team", "/x/team")], "other", id="unmatched_folder_is_other"),
])
def test_savings_team(folder, roots, want):
    assert savings_team(folder, roots) == want


def test_symlink_and_dotdot_are_placed_by_path_text(tmp_path):
    alpha, beta = tmp_path / "alpha", tmp_path / "beta"
    alpha.mkdir()
    (beta / "child").mkdir(parents=True)
    (alpha / "link").symlink_to(beta / "child", target_is_directory=True)
    roots = [("alpha", str(alpha)), ("beta", str(beta))]
    assert savings_team(str(alpha / "link" / "work"), roots) == "alpha"
    assert savings_team(str(alpha / "link" / ".." / "work"), roots) == "alpha"
