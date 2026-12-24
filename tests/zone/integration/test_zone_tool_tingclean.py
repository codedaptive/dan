# codechi:test zit
"""Make cleans build products and checkout indexes independently."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys


def test_make_tingclean_and_clean(tmp_path):
    repo = Path(__file__).resolve().parents[3]
    home = tmp_path / "home"
    home.mkdir()
    log = tmp_path / "ccting.log"
    stub = tmp_path / "ccting-stub"
    stub.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$TING_LOG"\n', encoding="utf-8")
    stub.chmod(0o755)
    (tmp_path / "ccting").symlink_to(stub)
    env = {
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "HOME": str(home), "TMPDIR": str(tmp_path),
        "CODETEAM_CCTING": str(stub), "TING_LOG": str(log),
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }
    assert not {"MAKEFILES", "CODETEAM_HOME", "ZONE_TOOL", "PYTHONPATH"} & env.keys()
    checkouts = [tmp_path / name for name in ("A", "B", "C", "D", "E", "F", "G", "H", "I")]
    for checkout in checkouts:
        checkout.mkdir()
        subprocess.run(["git", "init", "-q", str(checkout)], env=env, check=True, capture_output=True, timeout=20)

    a, b, c, d, e, f, g, h, i = checkouts
    ting_ignore = "# Ting data files — local to each machine, not for committing; `*` ignores this folder, this file included.\n*\n".encode()
    child = subprocess.Popen([sys.executable, "-c", "pass"], env=env)
    assert child.wait(timeout=20) == 0
    for checkout in (a, b):
        index = checkout / ".ccting"
        index.mkdir()
        writer = json.dumps({"pid": child.pid, "mode": "builder", "root": str(checkout), "stateDir": "state"})
        assert len(writer) <= 512
        (index / "writer.pid").write_text(writer.ljust(512), encoding="utf-8")
        (index / "ccting.db").write_bytes(b"1234")
        (index / "ccting.db-wal").write_bytes(b"123")
        (index / ".gitignore").write_bytes(ting_ignore)
    (a / ".ccting/ccting-search-other.db").write_bytes(b"search kept")
    (f / ".ccting").mkdir()
    (f / ".ccting/ccting.db").write_bytes(b"foreign db")
    (f / ".ccting/ccting-search-other.db").write_bytes(b"foreign search")
    (f / ".ccting/.gitignore").write_bytes(b"*")
    before_b = {p.name: p.read_bytes() for p in (b / ".ccting").iterdir()}
    (a / ".ccting/notes").write_bytes(b"foreign")
    (a / ".ccting/ccting-search-dir").mkdir()
    (a / ".ccting/ccting-search-dir/x.db").write_bytes(b"nested")
    outside = tmp_path / "outside-file"
    outside.write_bytes(b"protected")
    (a / ".ccting/ccting-search-link.db").symlink_to(outside)
    linked_index = tmp_path / "linked-index"
    linked_index.mkdir()
    (linked_index / "ccting.db").write_bytes(b"linked protected")
    (d / ".ccting").symlink_to(linked_index, target_is_directory=True)
    (a / "target").mkdir()
    (a / "target/product").write_bytes(b"build")
    (a / "subfolder").mkdir()
    (tmp_path / ".ccting").mkdir()
    (tmp_path / ".ccting/ccting.db").write_bytes(b"parent")
    state = home / ".local/state/ccting"
    state.mkdir(parents=True)
    (state / "state").write_bytes(b"home")

    def make(checkout, target, *, from_outside=False):
        return subprocess.run(
            ["make", *(["-C", str(checkout)] if from_outside else []), "-f", str(repo / "zone/zone.mk"), target],
            cwd=tmp_path if from_outside else checkout, env=env, capture_output=True, text=True, timeout=20,
        )

    first = make(a / "subfolder", "tingclean")
    assert first.returncode == 0, first.stderr
    assert f"tingclean: 519 bytes reclaimed from {a / '.ccting'}" in first.stdout
    print("tingclean reclaimed 519 bytes")
    assert {p.name for p in (a / ".ccting").iterdir()} == {
        ".gitignore", "notes", "ccting-search-dir", "ccting-search-link.db", "ccting-search-other.db",
    }
    assert (a / ".ccting/.gitignore").read_bytes() == ting_ignore
    assert (a / ".ccting/ccting-search-other.db").read_bytes() == b"search kept"
    assert (a / ".ccting/notes").read_bytes() == b"foreign"
    assert (a / ".ccting/ccting-search-dir/x.db").read_bytes() == b"nested"
    assert (a / ".ccting/ccting-search-link.db").is_symlink()
    assert os.readlink(a / ".ccting/ccting-search-link.db") == str(outside)
    assert outside.read_bytes() == b"protected"
    assert (a / "target/product").read_bytes() == b"build"
    assert {p.name: p.read_bytes() for p in (b / ".ccting").iterdir()} == before_b
    assert (tmp_path / ".ccting/ccting.db").read_bytes() == b"parent"
    assert (state / "state").read_bytes() == b"home"
    assert log.read_text().splitlines() == [f"project remove {a}"]

    second = make(a, "tingclean")
    assert second.returncode == 0, second.stderr
    assert f"tingclean: 0 bytes reclaimed from {a / '.ccting'}" in second.stdout
    absent = make(c, "tingclean")
    assert absent.returncode == 0, absent.stderr
    assert f"tingclean: 0 bytes reclaimed from {c / '.ccting'}" in absent.stdout
    linked = make(d, "tingclean")
    assert linked.returncode != 0
    assert str(d / ".ccting") in linked.stderr
    assert (d / ".ccting").is_symlink()
    assert (linked_index / "ccting.db").read_bytes() == b"linked protected"
    foreign = make(f, "tingclean")
    assert foreign.returncode != 0
    assert "not proven" in foreign.stderr
    assert (f / ".ccting/ccting.db").read_bytes() == b"foreign db"
    assert (f / ".ccting/ccting-search-other.db").read_bytes() == b"foreign search"
    assert (f / ".ccting/.gitignore").read_bytes() == b"*"
    assert log.read_text().splitlines() == [f"project remove {a}"]

    (a / ".ccting/ccting.db").write_bytes(b"fresh")
    fresh = {str(p.relative_to(a / ".ccting")): (
        ("link", os.readlink(p)) if p.is_symlink() else ("dir",) if p.is_dir() else ("file", p.read_bytes())
    ) for p in (a / ".ccting").rglob("*")}
    clean = make(a, "clean")
    assert clean.returncode == 0, clean.stderr
    assert not (a / "target").exists()
    assert {str(p.relative_to(a / ".ccting")): (
        ("link", os.readlink(p)) if p.is_symlink() else ("dir",) if p.is_dir() else ("file", p.read_bytes())
    ) for p in (a / ".ccting").rglob("*")} == fresh
    assert {p.name: p.read_bytes() for p in (b / ".ccting").iterdir()} == before_b
    assert log.read_text().splitlines() == [f"project remove {a}"]

    (e / ".ccting").mkdir()
    writer = json.dumps({"pid": child.pid, "mode": "builder", "root": str(e), "stateDir": "state"})
    assert len(writer) <= 512
    (e / ".ccting/writer.pid").write_text(writer.ljust(512), encoding="utf-8")
    (e / ".ccting/ccting.db").write_bytes(b"123456")
    (e / ".ccting/.gitignore").write_bytes(ting_ignore)
    (e / ".ccting/notes").write_bytes(b"keep")
    (e / "target").mkdir()
    (e / "target/product").write_bytes(b"build")
    outside_tingclean = make(e, "tingclean", from_outside=True)
    assert outside_tingclean.returncode == 0, outside_tingclean.stderr
    assert f"tingclean: 518 bytes reclaimed from {e / '.ccting'}" in outside_tingclean.stdout
    print("outside make tingclean reclaimed 518 bytes")
    kept = {p.name: p.read_bytes() for p in (e / ".ccting").iterdir()}
    assert kept == {".gitignore": ting_ignore, "notes": b"keep"}
    assert (e / "target/product").read_bytes() == b"build"
    outside_clean = make(e, "clean", from_outside=True)
    assert outside_clean.returncode == 0, outside_clean.stderr
    assert not (e / "target").exists()
    assert {p.name: p.read_bytes() for p in (e / ".ccting").iterdir()} == kept
    assert log.read_text().splitlines() == [f"project remove {a}", f"project remove {e}"]

    tables = ("_storagekit_audit", "_storagekit_blobs", "_storagekit_migrations", "edge_overrides", "edges", "files",
              "hidden_totals", "name_segment_vocab", "nodes", "path_tombstones", "project_metadata",
              "reference_overrides", "search_lengths", "search_terms", "synthesis_inputs", "unresolved_refs")
    for checkout, names in ((g, ("users",)), (h, tables), (i, tables)):
        (checkout / ".ccting").mkdir()
        (checkout / ".ccting/.gitignore").write_bytes(ting_ignore)
        db = sqlite3.connect(checkout / ".ccting/ccting.db")
        for name in names:
            db.execute(f'CREATE TABLE "{name}" (id INTEGER)')
        db.commit()
        db.close()

    foreign_db = (g / ".ccting/ccting.db").read_bytes()
    foreign_idle = make(g, "tingclean")
    assert foreign_idle.returncode != 0
    assert "not proven" in foreign_idle.stderr
    assert (g / ".ccting/ccting.db").read_bytes() == foreign_db
    assert (g / ".ccting/.gitignore").read_bytes() == ting_ignore
    assert log.read_text().splitlines() == [f"project remove {a}", f"project remove {e}"]

    idle_size = (h / ".ccting/ccting.db").stat().st_size
    idle = make(h, "tingclean")
    assert idle.returncode == 0, idle.stderr
    assert f"tingclean: {idle_size} bytes reclaimed from {h / '.ccting'}" in idle.stdout
    assert not (h / ".ccting/ccting.db").exists()
    assert (h / ".ccting/.gitignore").read_bytes() == ting_ignore
    assert log.read_text().splitlines() == [f"project remove {a}", f"project remove {e}", f"project remove {h}"]

    held_path = i / ".ccting/ccting.db"
    held_bytes = held_path.read_bytes()
    holder = subprocess.Popen(
        [sys.executable, "-u", "-c", "import sys; f = open(sys.argv[1], 'rb'); print('ready'); sys.stdin.read()",
         str(held_path)], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert holder.stdout.readline().strip() == "ready"
        held = make(i, "tingclean")
        assert held.returncode != 0
        assert "open" in held.stderr
        assert held_path.read_bytes() == held_bytes
        assert (i / ".ccting/.gitignore").read_bytes() == ting_ignore
        assert log.read_text().splitlines() == [f"project remove {a}", f"project remove {e}", f"project remove {h}"]
    finally:
        holder.terminate()
        holder.communicate(timeout=20)
