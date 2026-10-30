"""report.main: writes the three files, refuses an --out inside --runs."""
import json
import os
import shlex

import pytest

from conftest import run_id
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


def test_main_writes_three_files(inputs, tmp_path, capsys):
    runs_dir, answers = inputs
    out = tmp_path / "out" / "nested"
    argv = ["--runs", str(runs_dir), "--answers", str(answers), "--out", str(out), "--round", "r1", "--seed", "4"]
    before = _tree(runs_dir)
    assert report.main(argv) == 0
    paths = [out / "report-r1.md", out / "blind-pack-r1.md", out / "blind-key-r1.json"]
    assert all(p.is_file() for p in paths)
    printed = capsys.readouterr().out
    assert all(str(p) in printed for p in paths)

    md = paths[0].read_text()
    assert "python3 model/reporting/report.py " + shlex.join(argv) in md
    assert any(NO_ANSWER in l and "no answer for case" in l for l in md.splitlines())

    key = json.loads(paths[2].read_text())
    assert key["seed"] == 4
    assert sorted(key["ids"].values()) == [R1, R2]
    pack = paths[1].read_text()
    assert "blind-key" not in pack
    assert R1 not in pack and R2 not in pack

    assert _tree(runs_dir) == before


def test_round_default_name(inputs, tmp_path):
    runs_dir, answers = inputs
    out = tmp_path / "out"
    assert report.main(["--runs", str(runs_dir), "--answers", str(answers), "--out", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["blind-key-round.json", "blind-pack-round.md", "report-round.md"]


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
    rc = report.main(["--runs", str(runs_dir), "--answers", str(answers), "--out", str(out)])
    assert rc == 2
    assert capsys.readouterr().err.strip() != ""
    assert _tree(runs_dir) == before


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
    rc = report.main(["--runs", str(runs_dir), "--answers", str(answers), "--out", str(out)])
    assert rc == 2
    assert capsys.readouterr().err.strip() != ""
    assert _tree(runs_dir) == before


def test_existing_symlink_at_output_name_is_replaced_not_written_through(inputs, tmp_path):
    runs_dir, answers = inputs
    target = runs_dir / R1 / "result.json"
    original = target.read_bytes()
    out = tmp_path / "out"
    out.mkdir()
    os.symlink(target, out / "report-r.md")
    assert report.main(["--runs", str(runs_dir), "--answers", str(answers), "--out", str(out), "--round", "r"]) == 0
    assert target.read_bytes() == original
    assert (out / "report-r.md").is_file() and not (out / "report-r.md").is_symlink()


@pytest.mark.parametrize("name", ["..", "a..b", "-x", ".hidden", "", "r\n"])
def test_refuses_unsafe_round_name(inputs, tmp_path, capsys, name):
    runs_dir, answers = inputs
    before = _tree(tmp_path)
    # `--round=<name>` so argparse takes "-x" as the value, not as an option.
    rc = report.main(["--runs", str(runs_dir), "--answers", str(answers), "--out", str(tmp_path / "out"),
                      f"--round={name}"])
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
    rc = report.main(["--runs", str(runs_dir), "--answers", str(answers), "--out", str(out),
                      "--round=x/../../runs/victim"])
    assert rc == 2
    assert capsys.readouterr().err.strip() != ""
    assert _tree(runs_dir) == before_tree
    assert _bytes(runs_dir) == before_bytes
