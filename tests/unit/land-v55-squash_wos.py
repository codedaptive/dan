"""Work orders in ccwuji squash source commits."""
import importlib
import sys
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_squash_wos")


@pytest.mark.parametrize("header,messages,range_name,expected", [
    ("base\nWuji-Squash-Of: source\n", "Wuji-Request: rwt-b\nWuji-Request: rwt-a\n\x00Wuji-Request: rwt-b\n\x00", "base..source", ["a", "b"]),
    ("base second\nmerge\n", "Wuji-Request: rwt-merge-wo\n\x00", "base..second", ["merge-wo"]),
    ("base\nWuji-Squash-Of: source\n", "fix: Request: middle), done\n\x00", "base..source", ["middle"]),
    ("base\nWuji-Squash-Of: source\n", "ordinary work\n\x00", "base..source", []),
], ids=["trailers-sorted-unique", "merge-parent", "request-mid-line", "no-names"])
def test_squash_wos(tmp_path, monkeypatch, header, messages, range_name, expected):
    answers = {("log", "-1", "--format=%P%n%B", "squash"): header,
               ("log", "--format=%B%x00", range_name): messages}
    def git(args, folder, cfg, env):
        assert (folder, cfg, env) == (tmp_path, tmp_path / "cfg", None)
        return SimpleNamespace(stdout=answers[tuple(args)])
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(history=lambda: "ccwuji", _git=git))
    assert cl.squash_wos(tmp_path, "squash", tmp_path / "cfg") == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
