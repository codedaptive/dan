import importlib
import json
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_move_divergent", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("copies,current,moved,error,expected,ancestors,read_fails", [
    pytest.param(("aaa", "bbb"), "aaa", True, "cannot read the squash",
                 "change xchange is divergent: current copy aaa (on zone/web), other copy bbb; zone/web has moved onto main; tell Orc", (), False, id="divergent-moved"),
    pytest.param(("aaa", "bbb"), "aaa", False, "cannot read the squash",
                 "change xchange is divergent: current copy aaa (on zone/web), other copy bbb; zone/web has not moved onto main; tell Orc", (), False, id="divergent-not-moved"),
    pytest.param(("aaa", "bbb"), None, False, "cannot read the squash",
                 "change xchange is divergent: copies aaa, bbb, none on zone/web; zone/web has not moved onto main; tell Orc", (), False, id="divergent-no-current"),
    pytest.param(("aaa", "bbb", "ccc"), "aaa", True, "cannot read the squash",
                 "change xchange is divergent: current copy aaa (on zone/web), other copies bbb, ccc; zone/web has moved onto main; tell Orc", (), False, id="three-copies"),
    pytest.param(("aaa",), "aaa", False, "cannot read the squash",
                 "cannot read the squash", (), False, id="not-divergent-keeps-error"),
    pytest.param(("bbb", "aaa"), "aaa", True, "cannot read the squash",
                 "change xchange is divergent: current copy aaa (on zone/web), other copy bbb; zone/web has moved onto main; tell Orc", ("bbb",), False, id="ancestor-not-current"),
    pytest.param(("aaa", "bbb"), "aaa", True,
                 "change xchange is divergent: commits aaa, bbb; nothing moved: abandon the stale one (jj abandon <commit>), then run squash again",
                 "change xchange is divergent: copies aaa, bbb; tell Orc", (), True, id="read-fails"),
])
def test_move_zones_onto(tmp_path, monkeypatch, capsys, copies, current, moved, error, expected, ancestors, read_fails):
    (tmp_path / "zwt/web").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={}, c=lambda key, default: default, notify=Mock())
    jj = cl.codeteam_jj

    def current_commit(repo, revision, **kwargs):
        if revision == "xchange" and len(copies) > 1:
            raise jj.Divergent("xchange", copies)
        return ("xchange", current or copies[0])

    def log(repo, revset, template, config, run=None):
        if "&" in revset:
            left, right = (part.strip() for part in revset.split("&"))
            left = left.removeprefix("change_id(").removesuffix(")")
            if read_fails and left in copies:
                raise jj.JjError("cannot read zone bookmark")
            matches = left == current or right == "::zone/web" and (left in ancestors or left == "main" and moved)
            return left + "\n" if matches else ""
        return "".join(f"xchange {commit}\n" if "change_id ++" in template else f"{commit}\n" for commit in copies)

    fake = SimpleNamespace(JjError=jj.JjError, Divergent=jj.Divergent, current_commit=current_commit,
                           resolve_revision=current_commit, _log=log, squash_out=Mock(return_value="xchange"),
                           move_zones=Mock(return_value={"zone/web": SimpleNamespace(status="failed", error=error)}))
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    cl.save_approval(team, "web", "old", "review", None)
    approval = tmp_path / "approvals" / "old.json"
    before = approval.read_bytes()

    cl.move_zones_onto(team, "main", ["web"], tmp_path / "cfg")

    record = json.loads((tmp_path / cl.MOVES_FILE).read_text())["web"]
    output = capsys.readouterr().out
    note = team.notify.call_args.args
    assert approval.read_bytes() == before
    assert list(approval.parent.iterdir()) == [approval]
    assert "abandon" not in record + output + note[2]
    assert record == "failed: " + expected
    assert output == "zone/web: failed: " + expected + "\n"
    assert note == ("orc", "NOTE", "move of zone/web failed: " + expected)


def test_move_zones_onto_waits_to_widen(tmp_path, monkeypatch, capsys):
    (tmp_path / "zwt/orc").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={}, c=lambda key, default: default)
    error = cl.codeteam_jj.JjError("folder busy")
    error.answer = {"outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    widen = Mock(side_effect=[error, None])
    moved = SimpleNamespace(status="moved", conflicts={}, squash=None, squash_commit=None)
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(
        JjError=type(error), squash_out=Mock(return_value=None),
        move_zones=Mock(return_value={"zone/orc": moved}),
        zit_lock=lambda *args, **kwargs: nullcontext(), widen_folder=widen))
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=Mock()))

    cl.move_zones_onto(team, "main", ["orc"], tmp_path / "cfg", published="orc")

    assert widen.call_count == 2
    assert "not widened" not in capsys.readouterr().err


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
