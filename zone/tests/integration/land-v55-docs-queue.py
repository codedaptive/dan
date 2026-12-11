"""Docs jobs at publication, consumption, and release."""
import importlib
import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
ROOT = Path(__file__).resolve().parents[3]


def docs_module():
    spec = importlib.util.spec_from_file_location("docs_queue", ROOT / "bin/land_v55/docs_queue.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def job(number, change, requests, files, commit="commit"):
    return {"id": number, "time": "2026-01-01T00:00:00Z", "squash": change, "commit": commit,
            "requests": requests, "files": files}


def write_jobs(root, jobs):
    path = root / "land/docs-queue.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in jobs))
    return path


def invoke(cl, manifest, *args):
    try:
        result = cl.main([str(manifest), *args])
    except SystemExit as exc:
        return exc.code
    return 0 if result is None else result


@pytest.mark.parametrize("subjects", [
    pytest.param(["work one\n\nWuji-Request: rwt-first", "work two"], id="two-publishes"),
    pytest.param(["docs: follow squash A\n\nWuji-Request: rwt-docs"], id="docs-only-source"),
])
def test_publish_landing_docs_jobs(tmp_path, monkeypatch, subjects):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_docs_publish")
    with setup.v55_team(tmp_path, cl, land_extra='release = true\n') as team:
        team.notify = Mock()
        team.zone_moves_after_lock = []
        repo = team.repo
        base = setup.git_out(repo, "rev-parse", "HEAD")
        records = []
        for index, subject in enumerate(subjects, 1):
            source = setup.git_out(repo, "commit-tree", f"{base}^{{tree}}", "-p", base, "-m", subject)
            squash = setup.git_out(repo, "commit-tree", f"{base}^{{tree}}", "-p", base,
                                   "-m", f"squash {index}\n\nWuji-Squash-Of: {source}")
            rec = {"change_id": f"change-{index}", "zone": "app", "commit": squash,
                   "position": squash, "base": base, "changed": [f"app/file-{index}"]}
            (team.dir / cl.LANDING_FILE).write_text("{}")
            cl.publish_landing(team, rec["change_id"], rec, repo, published=squash)
            records.append((rec, squash))
            base = squash
        published = [json.loads(line) for line in (team.dir / cl.PUBLISHED_FILE).read_text().splitlines()]
        assert len(published) == len(subjects)
        path = team.root / "land/docs-queue.jsonl"
        if subjects[0].startswith("docs: follow squash "):
            assert not path.exists() or not path.read_text().strip()
            return
        assert path.exists()
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(rows) == 2
        for index, (row, (rec, target), pub) in enumerate(zip(rows, records, published), 1):
            assert row["id"] == index
            assert row["time"]
            assert row["squash"] == rec["change_id"]
            assert row["commit"] == target
            assert row["requests"] == pub.get("wos", []) == (["first"] if index == 1 else [])
            assert row["files"] == rec["changed"]


@pytest.mark.parametrize("case", ["missing", "empty", "single", "equal", "different", "repeat", "done-one", "done-through", "unknown"])
def test_docs_next_and_done(tmp_path, case):
    docs = docs_module()
    rows = [job(1, "A", ["r1", "r2"], ["b", "a"]),
            job(2, "B", ["r2", "r3"], ["a", "b"]),
            job(3, "C", ["r4"], ["c"])]
    if case == "missing":
        assert docs.docs_next(tmp_path) is None
        return
    if case == "empty":
        rows = []
    elif case in ("single", "repeat"):
        rows = rows[:1]
    elif case == "different":
        rows = [rows[0], rows[2]]
    path = write_jobs(tmp_path, rows)
    before = path.read_bytes()
    if case == "unknown":
        with pytest.raises(ValueError):
            docs.docs_done(tmp_path, 99)
        return
    if case in ("done-one", "done-through"):
        docs.docs_done(tmp_path, 1 if case == "done-one" else 2)
    result = docs.docs_next(tmp_path)
    if case == "empty":
        assert result is None
        return
    expected = {
        "single": (1, ["A"], ["r1", "r2"], ["a", "b"]),
        "repeat": (1, ["A"], ["r1", "r2"], ["a", "b"]),
        "equal": (2, ["A", "B"], ["r1", "r2", "r3"], ["a", "b"]),
        "different": (1, ["A"], ["r1", "r2"], ["a", "b"]),
        "done-one": (2, ["B"], ["r2", "r3"], ["a", "b"]),
        "done-through": (3, ["C"], ["r4"], ["c"]),
    }[case]
    assert (result["id"], result["squash"], result["requests"], result["files"]) == expected
    if case == "repeat":
        assert docs.docs_next(tmp_path) == result
        assert path.read_bytes() == before


@pytest.mark.parametrize("case", ["empty", "next", "done", "unknown"])
def test_docs_cli(tmp_path, monkeypatch, capsys, case):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_docs_cli")
    with setup.v55_team(tmp_path, cl) as team:
        if case != "empty":
            write_jobs(team.root, [job(1, "A", ["r1"], ["a"])])
        args = ("docs-next",) if case in ("empty", "next") else ("docs-done", "99" if case == "unknown" else "1")
        assert invoke(cl, team.manifest, *args) == (5 if case == "unknown" else 0)
        if case in ("empty", "next"):
            result = json.loads(capsys.readouterr().out)
            if case == "empty":
                assert result is None
            else:
                assert (result["id"], result["squash"], result["requests"], result["files"]) == (1, ["A"], ["r1"], ["a"])
        elif case == "done":
            assert invoke(cl, team.manifest, "docs-next") == 0
            assert json.loads(capsys.readouterr().out) is None
