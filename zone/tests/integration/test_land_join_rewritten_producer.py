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
from dan.model.errors import WujiRefused
from dan.testing.landing_folders import exit_code
from real_requests import jin_processes
from test_land_feature_children import feature_case
from test_landing_sets_held import standin_ting


@pytest.mark.parametrize(
    "case", ["rewritten-producer", "real-conflict", "overlapping-clean", "replay-mismatch",
             "post-move-mismatch", "ordinary", "gate-refusal-then-fix", "joined-before-verification",
             "wuji-refused-unmoved"],
)
def test_cmd_join_rewritten_producer(tmp_path, monkeypatch, capsys, case):
    c = feature_case(tmp_path, monkeypatch)
    web = tmp_path / "zwt/web"
    app = tmp_path / "zwt/app"
    lines = [f"line {number:02}\n" for number in range(20)]
    c.ports.history.wuji.zone_folder(c.repo, "web", web)
    c.git(web, "sparse-checkout", "add", "app")
    if case in ("overlapping-clean", "replay-mismatch", "post-move-mismatch"):
        (web / "app/base").write_text("".join(lines))
        c.git(web, "add", "app/base")
        c.git(web, "commit", "-m", "shared starting content")
        c.git(app, "merge", "--ff-only", c.git(web, "rev-parse", "HEAD"))
    (web / "web/producer").write_text("original producer\n")
    c.git(web, "add", "web/producer")
    c.git(web, "commit", "-m", "producer before rewrite")
    old_producer = c.git(web, "rev-parse", "HEAD")
    c.ports.features.cut("P")
    c.ports.features.cut("A", parent="P", group="web")
    c.ports.features.close("A")
    args = parser().parse_args([str(c.team.manifest), "wo-cut", "app", "B", "--goal", "consumer",
                                "--done", "consumer joins", "--parent", "P",
                                *([] if case == "ordinary" else ["--depends-on", "A"])])
    assert exit_code(cmd_wo_cut, c.ports, c.team, args) == 0
    tree = Path(c.team.wo("B")["tree"])
    own_path = "app/base" if case in ("real-conflict", "overlapping-clean", "replay-mismatch",
                                      "post-move-mismatch") else "app/child"
    consumer = "consumer work\n" if own_path == "app/child" or case == "real-conflict" else (
        "".join(["consumer work\n", *lines[1:]])
    )
    (tree / own_path).write_text(consumer)
    c.git(tree, "add", own_path)
    c.git(tree, "commit", "-m", "consumer work")
    original_tip = c.git(tree, "rev-parse", "HEAD")
    original_zone = c.git(c.repo, "rev-parse", "zone/app")
    original_record = c.team.wo("B")
    original_patch = own_patch_hash(c.ports, c.team, tree, original_record["base"])
    if case != "ordinary":
        assert old_producer in c.git(tree, "rev-list", "HEAD").splitlines()

    marker = tmp_path / "checks-run"
    c.team.m["land"]["check_command"] = [
        "sh", "-c", f"printf x >> {shlex.quote(str(marker))}; printf '%s' '{{\"exit\":0,\"findings\":[]}}'"
    ]
    assert tool_check(c.ports, c.team, tree, "B", []) == 0
    checks = c.team.dir / "checks/B.jsonl"
    original_check = json.loads(checks.read_text().splitlines()[-1])
    original_partners = c.ports.history.wuji.status(tree).get("partners")
    if case != "ordinary":
        assert any(partner["zone"] == "web" and partner["tip"] == old_producer for partner in original_partners)
    if case == "ordinary":
        c.git(tree, "commit", "--amend", "-m", "same tree, new identity")
        assert c.git(tree, "rev-parse", "HEAD") != original_tip
        assert c.git(tree, "rev-parse", "HEAD^{tree}") == original_check["tree"]
        original_tip = c.git(tree, "rev-parse", "HEAD")
    else:
        (web / "web/producer").write_text("current producer\n")
        if case == "real-conflict":
            (web / "app/base").write_text("producer work\n")
            c.git(web, "add", "app/base")
        elif case in ("overlapping-clean", "post-move-mismatch"):
            (web / "app/base").write_text("".join([*lines[:18], "producer work\n", *lines[19:]]))
            c.git(web, "add", "app/base")
        elif case == "replay-mismatch":
            c.git(web, "mv", "app/base", "app/renamed")
        c.git(web, "add", "web/producer")
        c.git(web, "commit", "--amend", "-m", "rewritten producer")
        assert old_producer not in c.git(web, "rev-list", "HEAD").splitlines()
    current_producer = c.git(web, "rev-parse", "HEAD")
    if case == "replay-mismatch":
        replayed_tree = c.git(tree, "merge-tree", "--write-tree", f"--merge-base={original_tip}^",
                              current_producer, original_tip).splitlines()[0]
        assert c.git(tree, "diff", "--name-only", current_producer, replayed_tree).splitlines() == ["app/renamed"]
        assert c.git(tree, "show", f"{replayed_tree}:app/renamed") == consumer.rstrip("\n")
    if case == "post-move-mismatch":
        wuji = c.ports.history.wuji
        real_join = wuji.join

        def changed_replay(folder, partners=(), *, wait=True):
            answer = real_join(folder, partners, wait=wait)
            if answer.get("outcome") == "rebased":
                (tree / own_path).write_text("mismatched replay\n" + "".join(lines[1:18])
                                             + "producer work\n" + lines[19])
                c.git(tree, "add", own_path)
                c.git(tree, "commit", "--amend", "--no-edit")
            return answer

        monkeypatch.setattr(wuji, "join", changed_replay)
    advanced = []
    if case == "joined-before-verification":
        def joined_unproved(folder, partners=(), *, wait=True):
            assert c.git(app, "rev-parse", "HEAD") == original_zone
            (app / "app/child").write_text("unproved consumer work\n")
            c.git(app, "add", "app/child")
            c.git(app, "commit", "-m", "unproved consumer work")
            advanced.append(c.git(app, "rev-parse", "HEAD"))
            return {"ok": True, "outcome": "joined", "from": original_zone,
                    "to": advanced[0], "request_from": original_tip}

        monkeypatch.setattr(c.ports.history.wuji, "join", joined_unproved)
    if case == "wuji-refused-unmoved":
        def refuse_join(folder, partners=(), *, wait=True):
            assert c.team.wo("B")["rewritten_replay"]["inputs"] == {"web": old_producer}
            raise WujiRefused({"ok": False, "outcome": "refused", "partner": "web",
                               "files": ["app/child"]}, verb="join")

        monkeypatch.setattr(c.ports.history.wuji, "join", refuse_join)
    if case in ("rewritten-producer", "gate-refusal-then-fix"):
        ting_calls = standin_ting(tmp_path, c.ports)
    if case == "gate-refusal-then-fix":
        fixed = "fixed consumer work\n"

        def prove(folder):
            refusal = None if (folder / own_path).read_text() == fixed else "consumer fix needed"
            return {"exit": 3 if refusal else 0, "refusal": refusal}

        c.team.m["land"]["jin"] = 2
        calls = jin_processes(c.ports, monkeypatch, prove)
        base = c.ports.wuji_base(tree)
        capsys.readouterr()
        assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B")) == 3
        refusal = capsys.readouterr()
        assert "Jin did not prove the request" in refusal.err
        assert "consumer fix needed" in refusal.err
        assert c.git(c.repo, "rev-parse", "zone/app") == original_zone
        assert c.git(tree, "rev-parse", "HEAD") == original_tip
        assert c.ports.wuji_base(tree) == base
        assert "rewritten_replay" not in c.team.wo("B")
        assert [call[:3] for call in calls] == [("sync", tree, original_tip), ("prove", tree, original_tip)]
        calls.clear()

        consumer = fixed
        (tree / own_path).write_text(consumer)
        c.git(tree, "add", own_path)
        c.git(tree, "commit", "-m", "fix consumer work")
        original_tip = c.git(tree, "rev-parse", "HEAD")
        original_patch = own_patch_hash(c.ports, c.team, tree, base)
        assert tool_check(c.ports, c.team, tree, "B", []) == 0
    capsys.readouterr()

    result = exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B"))
    output = capsys.readouterr()
    if case == "gate-refusal-then-fix":
        assert result == 0, output.out + output.err
        assert "pinned inputs kept" not in output.out + output.err
        checked_tree = c.git(tree, "rev-parse", f"{original_tip}^{{tree}}")
        [carried] = [row for row in map(json.loads, checks.read_text().splitlines())
                     if row.get("carried_from") == checked_tree]
        replayed = carried["commit"]
        assert replayed != original_tip
        assert current_producer in c.git(tree, "rev-list", replayed).splitlines()
        assert c.git(tree, "show", f"{replayed}:{own_path}") == consumer.rstrip("\n")
        assert [call[:3] for call in calls] == [("sync", tree, original_tip), ("prove", tree, original_tip),
                                                ("sync", tree, replayed), ("prove", tree, replayed)]
    if case == "joined-before-verification":
        assert len(advanced) == 1
        assert c.git(c.repo, "rev-parse", "zone/app") == advanced[0] != original_zone
        assert c.git(c.repo, "rev-parse", f"{advanced[0]}^") == original_zone
        assert c.git(c.repo, "diff", "--name-only", original_zone, advanced[0]).splitlines() == ["app/child"]
        assert c.git(c.repo, "show", f"{advanced[0]}:app/child") == "unproved consumer work"
        message = output.out + output.err
        assert result == 3, message
        assert "not-joined B" in message
        assert "pinned inputs kept" in message
        assert "coordinator" in message
        assert "zone/app" in message
        assert c.team.wo("B")["rewritten_replay"]["inputs"] == {"web": old_producer}
        return
    if case == "wuji-refused-unmoved":
        message = output.out + output.err
        assert result == 3, message
        assert "web" in message and "app/child" in message
        assert c.git(c.repo, "rev-parse", "zone/app") == original_zone
        assert c.git(tree, "rev-parse", "HEAD") == original_tip
        assert "rewritten_replay" not in c.team.wo("B")
        return
    if case == "post-move-mismatch":
        assert result == 3
        assert "own diff" in output.out + output.err
        assert "differs" in output.out + output.err
        moved_tip = c.git(tree, "rev-parse", "HEAD")
        assert moved_tip != original_tip
        partners = c.ports.history.wuji.status(tree).get("partners")
        assert any(partner["zone"] == "web" and partner["tip"] == current_producer for partner in partners)
        moved_base = c.ports.wuji_base(tree)
        assert current_producer in c.git(tree, "rev-list", moved_base).splitlines()
        assert own_patch_hash(c.ports, c.team, tree, moved_base) != original_patch
        pin = c.team.wo("B")["rewritten_replay"]
        assert pin["inputs"] == {"web": old_producer}
        assert c.git(c.repo, "rev-parse", "zone/app") == original_zone
        assert c.team.wo("B")["base"] == original_record["base"]
        assert c.git(tree, "show", f"{original_tip}:{own_path}") == consumer.rstrip("\n")
        assert tool_check(c.ports, c.team, tree, "B", []) == 0
        assert c.team.wo("B")["base"] == original_record["base"]
        capsys.readouterr()
        assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B")) == 3
        retry = capsys.readouterr()
        assert "own diff" in retry.out + retry.err
        assert "differs" in retry.out + retry.err
        assert c.team.wo("B")["rewritten_replay"] == pin
        assert c.git(c.repo, "rev-parse", "zone/app") == original_zone
        assert c.team.wo("B")["base"] == original_record["base"]
        assert c.git(tree, "show", f"{original_tip}:{own_path}") == consumer.rstrip("\n")
        return
    if case in ("real-conflict", "replay-mismatch"):
        assert result == (2 if case == "real-conflict" else 3)
        if case == "real-conflict":
            assert "app/base" in output.out + output.err
        else:
            assert "own diff replayed onto" in output.out + output.err
            assert "differs from the original" in output.out + output.err
        assert c.git(c.repo, "rev-parse", "zone/app") == original_zone
        assert c.git(tree, "rev-parse", "HEAD") == original_tip
        assert (tree / own_path).read_text() == consumer
        assert c.team.wo("B")["base"] == original_record["base"]
        assert c.team.wo("B").get("merge_parents") == original_record.get("merge_parents")
        assert c.ports.history.wuji.status(tree).get("partners") == original_partners
        assert original_check in [json.loads(line) for line in checks.read_text().splitlines()]
        return

    if case == "overlapping-clean":
        assert result == 3
        assert "tool-check not carried" in output.out + output.err
        assert "app/base in the own diff" in output.out + output.err
        assert c.git(c.repo, "rev-parse", "zone/app") == original_zone
        moved_base = c.ports.wuji_base(tree)
        assert current_producer in c.git(tree, "rev-list", moved_base).splitlines()
        assert own_patch_hash(c.ports, c.team, tree, moved_base) == original_patch
        assert c.git(tree, "diff", "--name-only", old_producer, current_producer).splitlines() == [
            "app/base", "web/producer"
        ]
        assert marker.read_text() == "x"
        assert tool_check(c.ports, c.team, tree, "B", []) == 0
        assert marker.read_text() == "xx"
        result = exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B"))
        assert marker.read_text() == "xx"

    assert result == 0
    joined = c.git(c.repo, "rev-parse", "zone/app")
    history = c.git(c.repo, "rev-list", joined).splitlines()
    assert current_producer not in history
    assert old_producer not in history
    assert "web/producer" not in c.git(c.repo, "ls-tree", "-r", "--name-only", joined).splitlines()
    assert c.git(c.repo, "diff", "--name-only", original_zone, joined).splitlines() == [own_path]
    assert c.git(c.repo, "show", f"{joined}:{own_path}") == consumer.rstrip("\n")
    assert own_patch_hash(c.ports, c.team, app, original_zone) == original_patch
    assert "rewritten_replay" not in c.team.wo("B")
    assert tree.exists()
    assert c.git(c.repo, "show", f"{original_tip}:{own_path}") == consumer.rstrip("\n")
    rows = [json.loads(line) for line in checks.read_text().splitlines()]
    assert original_check in rows
    if case == "rewritten-producer":
        assert [json.loads(line)["argv"] for line in ting_calls.read_text().splitlines()] == [
            ["affected", "-j", "-d", "5", "-f", own_path, "web/producer"],
            ["affected", "-j", "-d", "5", "-f", "web/producer", own_path],
        ]
        assert any(row.get("carried_from") == original_check["tree"] for row in rows)
    if case in ("rewritten-producer", "ordinary"):
        assert marker.read_text() == "x"
    if case == "rewritten-producer":
        first_head = c.git(tree, "rev-parse", "HEAD")
        (tree / "app/second").write_text("second consumer work\n")
        c.ports.history.wuji.save(tree, ("app/second",), "second consumer work")
        assert c.git(tree, "rev-parse", "HEAD") != first_head
        assert tool_check(c.ports, c.team, tree, "B", []) == 0
        assert marker.read_text() == "xx"
        assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B")) == 0
        assert "rewritten_join_head" not in c.team.wo("B")
        assert "rewritten_replay" not in c.team.wo("B")
        second_joined = c.git(c.repo, "rev-parse", "zone/app")
        assert second_joined != joined
        assert c.git(c.repo, "diff", "--name-only", joined, second_joined).splitlines() == ["app/second"]
        assert c.git(c.repo, "show", f"{second_joined}:app/second") == "second consumer work"
        history = c.git(c.repo, "rev-list", second_joined).splitlines()
        assert current_producer not in history
        assert old_producer not in history
        assert "web/producer" not in c.git(c.repo, "ls-tree", "-r", "--name-only", second_joined).splitlines()
        assert tree.exists()
    elif case == "ordinary":
        assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="B")) == 0
        assert c.git(c.repo, "rev-parse", "zone/app") == joined
        assert marker.read_text() == "x"
