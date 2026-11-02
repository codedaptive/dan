"""report.main: writes the report and key into --out and the blind pack alone into --pack-out, reads --scores,
refuses unsafe output folders, and a --pack-out that already holds anything but this round's pack."""
import json
import os
import shlex

import pytest

from conftest import run_id, scorer_json
import report

R1 = run_id("cr-01", "20261030T071407Z", "32d367")
R2 = run_id("cr-02", "20261030T081500Z", "a1b2c3")
NO_ANSWER = run_id("cr-99", "20261030T090000Z", "999999")
ANSWERS = {"cr-01": {"expected_verdict": "FAIL", "defects": [
               {"file": "zone/src/cache.rs", "lines": "621-630", "what": "stale key", "fix_commit": "b743202c0e"}]},
           "cr-02": {"expected_verdict": "PASS", "defects": []}}


def _tree(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


@pytest.fixture
def inputs(make_run, runs_dir, write_answers):
    make_run(R1, case="cr-01", final_text="**VERDICT: FAIL**\n\n### F1 — stale key\n**Severity:** high\n\n`cache.rs:625`\n")
    make_run(R2, case="cr-02", final_text="**VERDICT: PASS**")
    make_run(NO_ANSWER, case="cr-99", final_text="**VERDICT: PASS**")
    return runs_dir, write_answers(ANSWERS)


def _argv(runs_dir, answers, out, pack, *extra):
    return ["--runs", str(runs_dir), "--answers", str(answers), "--out", str(out), "--pack-out", str(pack), *extra]


def test_main_writes_report_and_key_to_out_and_pack_alone(inputs, tmp_path, capsys):
    runs_dir, answers = inputs
    out = tmp_path / "out" / "nested"
    pack_dir = tmp_path / "for-reader"
    argv = _argv(runs_dir, answers, out, pack_dir, "--round", "r1", "--seed", "4")
    before = _tree(runs_dir)
    assert report.main(argv) == 0
    paths = [out / "report-r1.md", pack_dir / "blind-pack-r1.md", out / "blind-key-r1.json"]
    assert all(p.is_file() for p in paths)
    assert sorted(p.name for p in pack_dir.iterdir()) == ["blind-pack-r1.md"]
    assert sorted(p.name for p in out.iterdir()) == ["blind-key-r1.json", "report-r1.md"]
    printed = capsys.readouterr().out
    assert all(str(p) in printed for p in paths)

    md = paths[0].read_text()
    assert "python3 model/reporting/report.py " + shlex.join(argv) in md
    assert any(NO_ANSWER in l and "no answer for case" in l for l in md.splitlines())

    key = json.loads(paths[2].read_text())
    assert key["seed"] == 4
    assert sorted(key["ids"].values()) == [R1, R2]
    pack = paths[1].read_text()
    assert "blind-key" not in pack and "report-" not in pack
    assert R1 not in pack and R2 not in pack

    assert _tree(runs_dir) == before


def test_round_default_name(inputs, tmp_path):
    runs_dir, answers = inputs
    out, pack = tmp_path / "out", tmp_path / "pack"
    assert report.main(_argv(runs_dir, answers, out, pack)) == 0
    assert sorted(p.name for p in out.iterdir()) == ["blind-key-round.json", "report-round.md"]
    assert sorted(p.name for p in pack.iterdir()) == ["blind-pack-round.md"]


def test_pack_out_required(inputs, tmp_path, capsys):
    runs_dir, answers = inputs
    with pytest.raises(SystemExit) as e:
        report.main(["--runs", str(runs_dir), "--answers", str(answers), "--out", str(tmp_path / "out")])
    assert e.value.code == 2
    assert not (tmp_path / "out").exists()


# ---------------------------------------------------------------- --scores

def test_scores_dir_joined(inputs, tmp_path, write_scores):
    runs_dir, answers = inputs
    d = write_scores([("Ra1", R1, "cr-01"), ("Ra2", R2, "cr-02")],
                     {"Ra1": scorer_json([False], verdict="FAIL"), "Ra2": scorer_json([], verdict="PASS")})
    out = tmp_path / "out"
    assert report.main(_argv(runs_dir, answers, out, tmp_path / "pack", "--scores", str(d))) == 0
    md = (out / "report-round.md").read_text()
    assert f"- scorer: {d}; scored 2 of 2; not yet scored 0 (left out of defects-found means)" in md
    # R1 cites the defect's file:line, but the scorer says not found: 0/1, with the candidate listed apart.
    assert any(l.startswith(f"| {R1} ") and "| 0/1 |" in l for l in md.splitlines())
    assert "defect 1 <- ### F1 — stale key" in md


def test_without_scores_all_not_yet_scored(inputs, tmp_path):
    runs_dir, answers = inputs
    out = tmp_path / "out"
    assert report.main(_argv(runs_dir, answers, out, tmp_path / "pack")) == 0
    md = (out / "report-round.md").read_text()
    assert "- scorer: none given; scored 0 of 2; not yet scored 2" in md
    assert f"- {R1}: no --scores given" in md and f"- {R2}: no --scores given" in md


@pytest.mark.parametrize("key_text", [None, "blind_id,run\nR,x\n"], ids=["no-key-file", "missing-column"])
def test_unreadable_blind_key_exit_2_nothing_written(inputs, tmp_path, capsys, key_text):
    runs_dir, answers = inputs
    d = tmp_path / "scorer"
    d.mkdir()
    if key_text is not None:
        (d / "blind-key.csv").write_text(key_text)
    before = _tree(tmp_path)
    rc = report.main(_argv(runs_dir, answers, tmp_path / "out", tmp_path / "pack", "--scores", str(d)))
    assert rc == 2
    assert "cannot read an input" in capsys.readouterr().err
    assert _tree(tmp_path) == before


# ---------------------------------------------------------------- refused output folders

@pytest.mark.parametrize("where", ["pack-is-out", "pack-inside-out", "out-inside-pack", "pack-inside-runs",
                                   "pack-is-out-existing", "pack-symlink-to-out"])
def test_refuses_pack_out_placement(inputs, tmp_path, capsys, where):
    runs_dir, answers = inputs
    out = tmp_path / "out"
    pack = {"pack-is-out": out, "pack-inside-out": out / "pack", "out-inside-pack": tmp_path / "pack",
            "pack-inside-runs": runs_dir / "pack", "pack-is-out-existing": out,
            "pack-symlink-to-out": tmp_path / "pack-link"}[where]
    if where == "out-inside-pack":
        out = pack / "out"
    if where == "pack-is-out-existing":
        out.mkdir()
    if where == "pack-symlink-to-out":
        out.mkdir()
        os.symlink(out, pack)
    before = _tree(tmp_path)
    rc = report.main(_argv(runs_dir, answers, out, pack))
    assert rc == 2
    assert "nothing written" in capsys.readouterr().err
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("stale", ["blind-key-x.json", "report-x.md", ".hidden", "blind-pack-other.md", "subdir/"],
                         ids=["stale-key", "stale-report", "hidden-file", "other-round-pack", "folder"])
def test_refuses_pack_out_holding_other_entries(inputs, tmp_path, capsys, stale):
    # The blind reader is given --pack-out whole: an earlier key or report left there would unblind the pack.
    runs_dir, answers = inputs
    out, pack = tmp_path / "out", tmp_path / "pack"
    pack.mkdir()
    if stale.endswith("/"):
        (pack / stale.rstrip("/")).mkdir()
    else:
        (pack / stale).write_text("{}")
    (pack / "blind-pack-x.md").write_text("old pack")
    before = _tree(tmp_path)
    rc = report.main(_argv(runs_dir, answers, out, pack, "--round", "x"))
    assert rc == 2
    err = capsys.readouterr().err
    assert "nothing written" in err and stale.rstrip("/") in err
    assert _tree(tmp_path) == before
    assert not out.exists()


@pytest.mark.parametrize("kind", ["folder", "symlink"])
def test_refuses_pack_out_whose_pack_name_is_not_a_regular_file(inputs, tmp_path, capsys, kind):
    # Only a regular file may sit at blind-pack-<round>.md: a folder there made the pack's os.replace fail after
    # the report was written; a symlink there points the blind reader's folder elsewhere.
    runs_dir, answers = inputs
    out, pack = tmp_path / "out", tmp_path / "pack"
    pack.mkdir()
    target = tmp_path / "elsewhere.md"
    target.write_text("not the pack")
    if kind == "folder":
        (pack / "blind-pack-x.md").mkdir()
    else:
        os.symlink(target, pack / "blind-pack-x.md")
    before = _tree(tmp_path)
    rc = report.main(_argv(runs_dir, answers, out, pack, "--round", "x"))
    assert rc == 2
    err = capsys.readouterr().err
    assert "nothing written" in err and "blind-pack-x.md" in err
    assert _tree(tmp_path) == before
    assert not out.exists()
    assert target.read_text() == "not the pack"


@pytest.mark.parametrize("name", ["report-x.md", "blind-key-x.json"])
def test_refuses_out_holding_a_folder_at_an_output_name(inputs, tmp_path, capsys, name):
    runs_dir, answers = inputs
    out, pack = tmp_path / "out", tmp_path / "pack"
    (out / name).mkdir(parents=True)
    before = _tree(tmp_path)
    rc = report.main(_argv(runs_dir, answers, out, pack, "--round", "x"))
    assert rc == 2
    err = capsys.readouterr().err
    assert "nothing written" in err and name in err
    assert _tree(tmp_path) == before
    assert not pack.exists()


def test_refuses_pack_out_that_is_a_file(inputs, tmp_path, capsys):
    runs_dir, answers = inputs
    pack = tmp_path / "pack"
    pack.write_text("")
    before = _tree(tmp_path)
    assert report.main(_argv(runs_dir, answers, tmp_path / "out", pack)) == 2
    assert "nothing written" in capsys.readouterr().err
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("prior", ["empty", "same-round-pack"])
def test_pack_out_empty_or_rerun_accepted(inputs, tmp_path, prior):
    runs_dir, answers = inputs
    out, pack = tmp_path / "out", tmp_path / "pack"
    pack.mkdir()
    if prior == "same-round-pack":
        (pack / "blind-pack-x.md").write_text("old pack")
    assert report.main(_argv(runs_dir, answers, out, pack, "--round", "x")) == 0
    assert sorted(p.name for p in pack.iterdir()) == ["blind-pack-x.md"]
    assert (pack / "blind-pack-x.md").read_text() != "old pack"


def test_pack_out_sibling_of_out_with_shared_prefix_allowed(inputs, tmp_path):
    # "out-pack" starts with "out" but is not inside it.
    runs_dir, answers = inputs
    assert report.main(_argv(runs_dir, answers, tmp_path / "out", tmp_path / "out-pack")) == 0


@pytest.mark.parametrize("where", ["inside", "same", "symlink"])
def test_refuses_out_inside_runs(inputs, tmp_path, capsys, where):
    runs_dir, answers = inputs
    if where == "inside":
        out = runs_dir / "reports"
    elif where == "same":
        out = runs_dir
    else:
        out = tmp_path / "link-out"
        os.symlink(runs_dir, out)
    before = _tree(runs_dir)
    rc = report.main(_argv(runs_dir, answers, out, tmp_path / "pack"))
    assert rc == 2
    assert capsys.readouterr().err.strip() != ""
    assert _tree(runs_dir) == before
    assert not (tmp_path / "pack").exists()


def _case_insensitive_fs(d) -> bool:
    probe = d / "case-probe"
    probe.write_text("")
    try:
        return (d / "CASE-PROBE").exists()
    finally:
        probe.unlink()


def test_refuses_case_variant_of_runs_dir(inputs, tmp_path, capsys):
    if not _case_insensitive_fs(tmp_path):
        pytest.skip("tmp_path's filesystem is case-sensitive: a case-variant path is a different folder there")
    runs_dir, answers = inputs
    out = runs_dir.parent / runs_dir.name.swapcase() / "sub"
    before = _tree(runs_dir)
    rc = report.main(_argv(runs_dir, answers, out, tmp_path / "pack"))
    assert rc == 2
    assert capsys.readouterr().err.strip() != ""
    assert _tree(runs_dir) == before


def test_existing_symlink_at_out_name_is_replaced_not_written_through(inputs, tmp_path):
    # --out only: a symlink at the pack's name in --pack-out is refused instead
    # (test_refuses_pack_out_whose_pack_name_is_not_a_regular_file).
    runs_dir, answers = inputs
    target = runs_dir / R1 / "result.json"
    original = target.read_bytes()
    out, pack = tmp_path / "out", tmp_path / "pack"
    out.mkdir()
    os.symlink(target, out / "report-r.md")
    os.symlink(target, out / "blind-key-r.json")
    assert report.main(_argv(runs_dir, answers, out, pack, "--round", "r")) == 0
    assert target.read_bytes() == original
    for p in (out / "report-r.md", out / "blind-key-r.json"):
        assert p.is_file() and not p.is_symlink()


@pytest.mark.parametrize("name", ["..", "a..b", "-x", ".hidden", "", "r\n"])
def test_refuses_unsafe_round_name(inputs, tmp_path, capsys, name):
    runs_dir, answers = inputs
    before = _tree(tmp_path)
    # `--round=<name>` so argparse takes "-x" as the value, not as an option.
    rc = report.main(_argv(runs_dir, answers, tmp_path / "out", tmp_path / "pack", f"--round={name}"))
    assert rc == 2
    assert capsys.readouterr().err.strip() != ""
    assert _tree(tmp_path) == before


def _bytes(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_round_cannot_escape_out_into_runs(inputs, tmp_path, capsys):
    # With <out>/report-x, <out>/blind-pack-x and <out>/blind-key-x present, "<out>/report-x/../../runs/victim.md"
    # resolves to <runs>/victim.md: without the --round check the outputs land in the runs dir.
    runs_dir, answers = inputs
    out = tmp_path / "out"
    for d in ("report-x", "blind-pack-x", "blind-key-x"):
        (out / d).mkdir(parents=True)
    before_tree, before_bytes = _tree(runs_dir), _bytes(runs_dir)
    rc = report.main(_argv(runs_dir, answers, out, tmp_path / "pack", "--round=x/../../runs/victim"))
    assert rc == 2
    assert capsys.readouterr().err.strip() != ""
    assert _tree(runs_dir) == before_tree
    assert _bytes(runs_dir) == before_bytes
