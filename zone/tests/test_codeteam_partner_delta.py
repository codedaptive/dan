import pytest

from codeteam_partner_delta import partner_delta


@pytest.mark.parametrize("partners, replies, own, expected", [
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/p.txt\0",
        ("diff", "--cached", "merge"): "",
    }, set(), {"src/p.txt"}, id="partner-only"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/p.txt\0src/shared.txt\0",
        ("diff", "--cached", "merge"): "",
    }, set(), {"src/p.txt", "src/shared.txt"}, id="both-sides-changed-index-is-merge"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/p.txt\0src/staged.txt\0",
        ("diff", "--cached", "merge"): "src/staged.txt\0",
    }, set(), {"src/p.txt"}, id="staged-own-content"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "p\n",
        ("diff", "p", "p"): "",
        ("diff", "--cached", "merge"): "src/own.txt\0",
    }, set(), set(), id="partner-ancestor"),
    pytest.param(["p", "q"], {
        ("merge-base", "head", "p"): "base-p\n",
        ("diff", "base-p", "p"): "src/p.txt\0",
        ("diff", "--cached", "merge"): "",
        ("merge-base", "head", "q"): "base-q\n",
        ("diff", "base-q", "q"): "src/q.txt\0",
    }, set(), {"src/p.txt", "src/q.txt"}, id="two-partners-union"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/shared.txt\0src/p.txt\0",
        ("diff", "--cached", "merge"): "",
    }, {"src/shared.txt"}, {"src/p.txt"}, id="own-both-sides-index-is-merge"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/old.txt\0src/new.txt\0src/p.txt\0",
        ("diff", "--cached", "merge"): "",
    }, {"src/old.txt", "src/new.txt"}, {"src/p.txt"}, id="own-rename-source-and-target"),
])
def test_partner_delta(tmp_path, partners, replies, own, expected):
    def git(*args, cwd):
        assert cwd == tmp_path
        if args[0] == "diff":
            assert args[1:4] == ("--name-only", "-z", "--no-renames")
            args = ("diff", *args[4:])
        return replies[args]

    assert partner_delta(git, tmp_path, "head", partners, "merge", own) == expected
