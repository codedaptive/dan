import json
import shlex
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.folders.join import cmd_join
from dan.landing.main.cli import parser
from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.testing.landing_folders import exit_code
from test_land_feature_children import feature_case
from test_landing_sets_held import standin_ting


@pytest.mark.parametrize("case", ["unaffected", "producer-reach", "producer-unknown", "zone-moves-again"])
def test_cmd_join_rewritten_producer_reach(tmp_path, monkeypatch, capsys, case):
    c = feature_case(tmp_path, monkeypatch)
    web, app = tmp_path / "zwt/web", tmp_path / "zwt/app"
    c.ports.history.wuji.zone_folder(c.repo, "web", web)
    c.git(web, "sparse-checkout", "add", "app")
    original_base = (web / "app/base").read_text()
    (web / "app/base").write_text("old producer base\n")
    (web / "web/producer").write_text("original producer\n")
    c.git(web, "add", "app/base", "web/producer")
    c.git(web, "commit", "-m", "producer before rewrite")
    old_producer = c.git(web, "rev-parse", "HEAD")
    c.ports.features.cut("P")
    c.ports.features.cut("A", parent="P", group="web")
    c.ports.features.close("A")
    args = [str(c.team.manifest), "wo-cut", "app", "B", "--goal", "consumer", "--done", "consumer joins",
            "--parent", "P", "--depends-on", "A"]
    assert exit_code(cmd_wo_cut, c.ports, c.team, parser().parse_args(args)) == 0
    tree = Path(c.team.wo("B")["tree"])
    (tree / "app/child").write_text("consumer work\n")
    c.git(tree, "add", "app/child")
    c.git(tree, "commit", "-m", "consumer work")
    original_tip = c.git(tree, "rev-parse", "HEAD")
    original_zone = c.git(c.repo, "rev-parse", "zone/app")
    original_patch = own_patch_hash(c.ports, c.team, tree, c.team.wo("B")["base"])
    assert old_producer in c.git(tree, "rev-list", "HEAD").splitlines()
    marker = tmp_path / "checks-run"
    c.team.m["land"]["check_command"] = ["sh", "-c", f"printf x >> {shlex.quote(str(marker))}; "
                                         "printf '%s' '{\"exit\":0,\"findings\":[]}'"]
    assert tool_check(c.ports, c.team, tree, "B", []) == 0
    checks = c.team.dir / "checks/B.jsonl"
    original_check = json.loads(checks.read_text().splitlines()[-1])
    (web / "app/base").write_text(original_base)
    (web / "web/producer").write_text("current producer\n")
    c.git(web, "add", "app/base", "web/producer")
    c.git(web, "commit", "--amend", "-m", "rewritten producer")
    current_producer = c.git(web, "rev-parse", "HEAD")
    assert old_producer not in c.git(web, "rev-list", "HEAD").splitlines()
    assert c.git(tree, "diff", "--name-only", old_producer, current_producer).splitlines() == ["app/base", "web/producer"]
    common = c.git(tree, "merge-base", old_producer, current_producer)
    assert c.git(tree, "diff", "--name-only", common, current_producer).splitlines() == ["web/producer"]
    answer = {"affectedTests": ["app/base"] if case == "producer-reach" else [],
              "completeness": {"complete": case != "producer-unknown", "reasons": []}, "staleFiles": []}
    ting_calls = standin_ting(tmp_path, c.ports, {"app/base": json.dumps(answer)})
    moves = []
    if case == "zone-moves-again":
        real_join = c.ports.history.wuji.join
        def advance_then_join(folder, partners=(), *, wait=True):
            if len(moves) == 1:
                (app / "app/zone-move").write_text("zone moves again\n")
                c.git(app, "add", "app/zone-move")
                c.git(app, "commit", "-m", "zone moves again")
            moves.append((c.git(tree, "rev-parse", "HEAD^{tree}"), c.git(app, "rev-parse", "HEAD")))
            return real_join(folder, partners, wait=wait)
        monkeypatch.setattr(c.ports.history.wuji, "join", advance_then_join)
    capsys.readouterr()
    result = exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B"))
    output = capsys.readouterr()
    expected_calls = [["affected", "-j", "-d", "5", "-f", "app/child", "app/base", "web/producer"],
                      ["affected", "-j", "-d", "5", "-f", "app/base", "app/child"]]
    if case in ("unaffected", "zone-moves-again"):
        expected_calls.append(["affected", "-j", "-d", "5", "-f", "web/producer", "app/child"])
    if case == "zone-moves-again":
        assert result == 3, output.out + output.err
        assert "tool-check not carried" in output.err and "the request moved again after the replay" in output.err
        assert len(moves) == 2 and moves[0][1] == original_zone and moves[1][1] != original_zone
        assert c.team.wo("B")["base"] == c.ports.wuji_base(tree)
        assert moves[1][1] in c.git(tree, "rev-list", c.ports.wuji_base(tree)).splitlines()
        assert c.git(c.repo, "rev-parse", "zone/app") == moves[1][1]
        assert c.git(c.repo, "diff", "--name-only", original_zone, moves[1][1]).splitlines() == ["app/zone-move"]
        assert "joined" not in c.team.wo("B") and marker.read_text() == "x" and tree.exists()
        rows = [json.loads(line) for line in checks.read_text().splitlines()]
        assert len(rows) == 2 and rows[0] == original_check
        assert rows[1]["carried_from"] == original_check["tree"] and rows[1]["tree"] == moves[1][0]
        assert rows[1]["tree"] != c.git(tree, "rev-parse", "HEAD^{tree}")
        assert [json.loads(line)["argv"] for line in ting_calls.read_text().splitlines()] == expected_calls
        return
    if case != "unaffected":
        assert result == 3, output.out + output.err
        assert "tool-check not carried" in output.out + output.err
        assert (": reach;" if case == "producer-reach" else ": unreadable:") in output.err
        moved_tip = c.git(tree, "rev-parse", "HEAD")
        moved_base = c.ports.wuji_base(tree)
        assert moved_tip != original_tip
        assert c.git(c.repo, "rev-parse", "zone/app") == original_zone
        assert current_producer in c.git(tree, "rev-list", moved_base).splitlines()
        assert own_patch_hash(c.ports, c.team, tree, moved_base) == original_patch
        assert c.git(tree, "show", f"{original_tip}:app/child") == "consumer work"
        assert tree.exists()
        record = c.team.wo("B")
        assert record["tree"] == str(tree)
        assert record["base"] == moved_base
        assert record["rewritten_verified"] is True
        assert "rewritten_replay" not in record
        assert [json.loads(line) for line in checks.read_text().splitlines()] == [original_check]
        assert marker.read_text() == "x"
        assert tool_check(c.ports, c.team, tree, "B", []) == 0
        assert marker.read_text() == "xx"
        checked_rows = [json.loads(line) for line in checks.read_text().splitlines()]
        assert len(checked_rows) == 2 and checked_rows[0] == original_check
        assert "carried_from" not in checked_rows[1]
        assert c.git(tree, "rev-parse", "HEAD") == moved_tip
        capsys.readouterr()
        result = exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B"))
        assert marker.read_text() == "xx"
        assert [json.loads(line) for line in checks.read_text().splitlines()] == checked_rows
    assert result == 0
    joined = c.git(c.repo, "rev-parse", "zone/app")
    history = c.git(c.repo, "rev-list", joined).splitlines()
    assert current_producer not in history and old_producer not in history
    assert c.git(c.repo, "diff", "--name-only", original_zone, joined).splitlines() == ["app/child"]
    assert c.git(c.repo, "show", f"{joined}:app/child") == "consumer work"
    assert own_patch_hash(c.ports, c.team, app, original_zone) == original_patch
    assert c.git(tree, "show", f"{original_tip}:app/child") == "consumer work"
    assert tree.exists() and "rewritten_replay" not in c.team.wo("B")
    if case == "unaffected":
        rows = [json.loads(line) for line in checks.read_text().splitlines()]
        assert original_check in rows
        assert any(row.get("carried_from") == original_check["tree"] for row in rows)
        assert marker.read_text() == "x"
        first_head = c.git(tree, "rev-parse", "HEAD")
        first_record = c.team.wo("B")
        assert first_record["rewritten_join_head"] == first_head
        first_calls = ting_calls.read_text()
        capsys.readouterr()
        assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B")) == 0
        assert "joined B:" in capsys.readouterr().out
        assert c.git(c.repo, "rev-parse", "zone/app") == joined
        assert c.git(tree, "rev-parse", "HEAD") == first_head
        assert c.team.wo("B") == first_record
        assert [json.loads(line) for line in checks.read_text().splitlines()] == rows
        assert ting_calls.read_text() == first_calls
        assert marker.read_text() == "x"
    assert [json.loads(line)["argv"] for line in ting_calls.read_text().splitlines()] == expected_calls
