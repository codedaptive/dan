import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.savings_team import savings_team


def test_whole_path_parts_do_not_confuse_team_names():
    roots = [("codeteam", "/x/team-codeteam"), ("codeteam-jj", "/x/team-codeteam-jj")]
    assert savings_team("/x/team-codeteam-jj/a", roots) == "codeteam-jj"
    assert savings_team("/x/team-codeteam-jj/a", roots[:1]) == "other"


def test_longest_normalized_root_wins_even_if_listed_first():
    assert savings_team("/x/team/sub/../sub/a", [("inner", "/x/team/sub/"), ("outer", "/x/team")]) == "inner"


def test_equal_root_matches_and_unmatched_folder_is_other():
    assert savings_team("/x/team/.", [("team", "/x/team/")]) == "team"
    assert savings_team("/elsewhere", [("team", "/x/team")]) == "other"
