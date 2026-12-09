"""Current versions of commits read by land."""
import importlib
import sys
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_current_commits_unit")


@pytest.mark.parametrize("history, commits, exact, expected", [
    ("ccwuji", ["old", "other"], False, ["old", "other"]),
    ("jj", ["old"], False, ["new"]),
    ("jj", ["old"], True, None),
    ("jj", ["other", "old", "last"], False, ["other-now", "new", "last-now"]),
], ids=["ccwuji", "non-exact", "exact", "order"])
def test_current_commits(tmp_path, monkeypatch, history, commits, exact, expected):
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value=history))
    versions = {"old": ("change-a", "new"), "other": ("change-b", "other-now"),
                "last": ("change-c", "last-now")}
    lookup = Mock(side_effect=lambda tree, commit, *, config: versions[commit])
    monkeypatch.setattr(cl.codeteam_jj, "current_commit", lookup)
    cfg = tmp_path / "config"
    if exact:
        with pytest.raises(cl.codeteam_jj.JjError) as error:
            cl.current_commits(tmp_path, commits, cfg, exact=exact)
        assert all(value in str(error.value) for value in ("change-a", "old", "new"))
    else:
        assert cl.current_commits(tmp_path, commits, cfg, exact=exact) == expected
    assert lookup.call_count == (0 if history == "ccwuji" else len(commits))


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
