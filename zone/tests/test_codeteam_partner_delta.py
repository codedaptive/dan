import pytest

from codeteam_partner_delta import partner_delta


@pytest.mark.parametrize("partners, replies, expected", [
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/p.txt\0",
        ("diff", "base", "head"): "",
        ("diff", "--cached", "p"): "",
    }, {"src/p.txt"}, id="partner-only"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/p.txt\0src/shared.txt\0",
        ("diff", "base", "head"): "src/shared.txt\0",
        ("diff", "--cached", "p"): "",
    }, {"src/p.txt"}, id="also-changed-by-own"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "base\n",
        ("diff", "base", "p"): "src/p.txt\0src/staged.txt\0",
        ("diff", "base", "head"): "",
        ("diff", "--cached", "p"): "src/staged.txt\0",
    }, {"src/p.txt"}, id="staged-own-content"),
    pytest.param(["p"], {
        ("merge-base", "head", "p"): "p\n",
        ("diff", "p", "p"): "",
        ("diff", "p", "head"): "src/own.txt\0",
        ("diff", "--cached", "p"): "src/own.txt\0",
    }, set(), id="partner-ancestor"),
    pytest.param(["p", "q"], {
        ("merge-base", "head", "p"): "base-p\n",
        ("diff", "base-p", "p"): "src/p.txt\0",
        ("diff", "base-p", "head"): "",
        ("diff", "--cached", "p"): "",
        ("merge-base", "head", "q"): "base-q\n",
        ("diff", "base-q", "q"): "src/q.txt\0",
        ("diff", "base-q", "head"): "",
        ("diff", "--cached", "q"): "",
    }, {"src/p.txt", "src/q.txt"}, id="two-partners-union"),
])
def test_partner_delta(tmp_path, partners, replies, expected):
    def git(*args, cwd):
        assert cwd == tmp_path
        if args[0] == "diff":
            assert args[1:4] == ("--name-only", "-z", "--no-renames")
            args = ("diff", *args[4:])
        return replies[args]

    assert partner_delta(git, tmp_path, "head", partners) == expected
