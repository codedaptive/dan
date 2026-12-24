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
    stub.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$TING_LOG"\n'
        'if [ "$1" = project ] && [ "$2" = list ]; then cat "$TING_PROJECTS"; exit 0; fi\n'
        'if [ "$1" = project ] && [ "$2" = remove ] && [ "$3" = "$TING_REOPEN_ROOT" ]; then\n'
        '  cp "$TING_REOPEN_RECORD" "$3/.ccting/writer.pid"\nfi\n'
        'if [ "$1" = project ] && [ "$2" = remove ] && [ "$3" = "$TING_REPLACE_ROOT" ]; then\n'
        '  cp "$TING_FOREIGN_DB" "$3/.ccting/replacement" && mv "$3/.ccting/replacement" "$3/.ccting/ccting.db"\nfi\n'
        'if [ "$1" = project ] && [ "$2" = remove ] && [ "$3" = "$TING_NEW_FILE_ROOT" ]; then\n'
        '  printf %s appeared > "$3/.ccting/ccting.db-wal"\nfi\n', encoding="utf-8",
    )
    stub.chmod(0o755)
    (tmp_path / "ccting").symlink_to(stub)
    env = {
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "HOME": str(home), "TMPDIR": str(tmp_path),
        "CODETEAM_CCTING": str(stub), "TING_LOG": str(log), "CODETEAM_QUEUE_DIR": str(tmp_path / "queue"),
        "TING_PROJECTS": str(tmp_path / "projects.json"), "TING_REOPEN_ROOT": str(tmp_path / "J"),
        "TING_REOPEN_RECORD": str(tmp_path / "reopen.json"), "TING_REPLACE_ROOT": str(tmp_path / "O"),
        "TING_FOREIGN_DB": str(tmp_path / "foreign.db"), "TING_NEW_FILE_ROOT": str(tmp_path / "P"),
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }
    assert not {"MAKEFILES", "CODETEAM_HOME", "ZONE_TOOL", "PYTHONPATH"} & env.keys()
    checkouts = [tmp_path / name for name in ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P")]
    for checkout in checkouts:
        checkout.mkdir()
        subprocess.run(["git", "init", "-q", str(checkout)], env=env, check=True, capture_output=True, timeout=20)
        (checkout / ".gitignore").write_text("/.ccting/\n/target/\n/subfolder/\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(checkout), "add", ".gitignore"], env=env, check=True, capture_output=True, timeout=20)
        subprocess.run(["git", "-C", str(checkout), "commit", "-qm", "fixture"], env=env, check=True, capture_output=True, timeout=20)

    a, b, c, d, e, f, g, h, i, j, k, l, m, n, o, p = checkouts
    (tmp_path / "queue").mkdir()
    (tmp_path / "projects.json").write_text(json.dumps({"projects": [{"root": str(path)} for path in (a, e, h, j, l, m, n, o, p)]}))
    ting_ignore = "# Ting data files — local to each machine, not for committing; `*` ignores this folder, this file included.\n*\n".encode()
    tables = ("_storagekit_audit", "_storagekit_blobs", "_storagekit_migrations", "edge_overrides", "edges", "files",
              "hidden_totals", "name_segment_vocab", "nodes", "path_tombstones", "project_metadata",
              "reference_overrides", "search_lengths", "search_terms", "synthesis_inputs", "unresolved_refs")

    def database(path, names):
        db = sqlite3.connect(path)
        for name in names:
            db.execute(f'CREATE TABLE "{name}" (id INTEGER)')
        db.commit()
        db.close()

    child = subprocess.Popen([sys.executable, "-c", "pass"], env=env)
    assert child.wait(timeout=20) == 0
    for checkout in (a, b):
        index = checkout / ".ccting"
        index.mkdir()
        writer = json.dumps({"pid": child.pid, "mode": "builder", "root": str(checkout), "stateDir": "state"})
        assert len(writer) <= 512
        (index / "writer.pid").write_text(writer.ljust(512), encoding="utf-8")
        database(index / "ccting.db", tables)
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

    a_bytes = (a / ".ccting/ccting.db").stat().st_size + 515
    first = make(a / "subfolder", "tingclean")
    assert first.returncode == 0, first.stderr
    assert f"tingclean: {a_bytes} bytes reclaimed from {a / '.ccting'}" in first.stdout
    print(f"tingclean reclaimed {a_bytes} bytes")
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
    assert log.read_text().splitlines() == ["project list --json", f"project remove {a}"]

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
    assert log.read_text().splitlines() == ["project list --json", f"project remove {a}"]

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
    assert log.read_text().splitlines() == ["project list --json", f"project remove {a}"]

    (e / ".ccting").mkdir()
    writer = json.dumps({"pid": child.pid, "mode": "builder", "root": str(e), "stateDir": "state"})
    assert len(writer) <= 512
    (e / ".ccting/writer.pid").write_text(writer.ljust(512), encoding="utf-8")
    database(e / ".ccting/ccting.db", tables)
    (e / ".ccting/.gitignore").write_bytes(ting_ignore)
    (e / ".ccting/notes").write_bytes(b"keep")
    (e / "target").mkdir()
    (e / "target/product").write_bytes(b"build")
    e_bytes = (e / ".ccting/ccting.db").stat().st_size + 512
    outside_tingclean = make(e, "tingclean", from_outside=True)
    assert outside_tingclean.returncode == 0, outside_tingclean.stderr
    assert f"tingclean: {e_bytes} bytes reclaimed from {e / '.ccting'}" in outside_tingclean.stdout
    print(f"outside make tingclean reclaimed {e_bytes} bytes")
    kept = {p.name: p.read_bytes() for p in (e / ".ccting").iterdir()}
    assert kept == {".gitignore": ting_ignore, "notes": b"keep"}
    assert (e / "target/product").read_bytes() == b"build"
    outside_clean = make(e, "clean", from_outside=True)
    assert outside_clean.returncode == 0, outside_clean.stderr
    assert not (e / "target").exists()
    assert {p.name: p.read_bytes() for p in (e / ".ccting").iterdir()} == kept
    assert log.read_text().splitlines() == ["project list --json", f"project remove {a}", "project list --json", f"project remove {e}"]

    for checkout, names in ((g, ("users",)), (h, tables), (i, tables), (j, tables), (k, tables), (l, tables),
                            (m, tables), (n, ("users",)), (o, tables), (p, tables)):
        (checkout / ".ccting").mkdir()
        (checkout / ".ccting/.gitignore").write_bytes(ting_ignore)
        database(checkout / ".ccting/ccting.db", names)
    database(tmp_path / "foreign.db", ("users",))

    foreign_db = (g / ".ccting/ccting.db").read_bytes()
    foreign_idle = make(g, "tingclean")
    assert foreign_idle.returncode != 0
    assert "not proven" in foreign_idle.stderr
    assert (g / ".ccting/ccting.db").read_bytes() == foreign_db
    assert (g / ".ccting/.gitignore").read_bytes() == ting_ignore
    assert log.read_text().splitlines() == ["project list --json", f"project remove {a}", "project list --json", f"project remove {e}"]

    idle_size = (h / ".ccting/ccting.db").stat().st_size
    idle = make(h, "tingclean")
    assert idle.returncode == 0, idle.stderr
    assert f"tingclean: {idle_size} bytes reclaimed from {h / '.ccting'}" in idle.stdout
    assert not (h / ".ccting/ccting.db").exists()
    assert (h / ".ccting/.gitignore").read_bytes() == ting_ignore
    assert log.read_text().splitlines() == ["project list --json", f"project remove {a}", "project list --json", f"project remove {e}",
                                           "project list --json", f"project remove {h}"]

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
        assert log.read_text().splitlines() == ["project list --json", f"project remove {a}", "project list --json", f"project remove {e}",
                                           "project list --json", f"project remove {h}"]
    finally:
        holder.terminate()
        holder.communicate(timeout=20)

    reopened_before = {p.name: p.read_bytes() for p in (j / ".ccting").iterdir()}
    reopened_child = subprocess.Popen(
        [sys.executable, "-u", "-c", "import sys; print('ready'); sys.stdin.read()"], env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert reopened_child.stdout.readline().strip() == "ready"
        record = {"pid": reopened_child.pid, "root": str(j), "mode": "builder", "stateDir": "state"}
        (tmp_path / "reopen.json").write_text(json.dumps(record), encoding="utf-8")
        reopened = make(j, "tingclean")
        assert reopened.returncode != 0
        assert "reopened" in reopened.stderr
        assert {name: (j / ".ccting" / name).read_bytes() for name in reopened_before} == reopened_before
        assert json.loads((j / ".ccting/writer.pid").read_text()) == record
    finally:
        reopened_child.terminate()
        reopened_child.communicate(timeout=20)

    expected_log = ["project list --json", f"project remove {a}", "project list --json", f"project remove {e}",
                    "project list --json", f"project remove {h}", "project list --json", f"project remove {j}"]
    assert log.read_text().splitlines() == expected_log
    unregistered_before = {p.name: p.read_bytes() for p in (k / ".ccting").iterdir()}
    unregistered = make(k, "tingclean")
    assert unregistered.returncode != 0
    assert "not registered" in unregistered.stderr
    assert {p.name: p.read_bytes() for p in (k / ".ccting").iterdir()} == unregistered_before
    expected_log.append("project list --json")
    assert log.read_text().splitlines() == expected_log

    (l / "untracked.txt").write_bytes(b"work")
    dirty_before = {p.name: p.read_bytes() for p in (l / ".ccting").iterdir()}
    dirty = make(l, "tingclean")
    assert dirty.returncode != 0
    assert "not quiesced" in dirty.stderr
    assert {p.name: p.read_bytes() for p in (l / ".ccting").iterdir()} == dirty_before
    assert log.read_text().splitlines() == expected_log

    job = dict(ticket="active", kind="test", state="running", submitted=1, key="k", command=["test"],
               worktree=str(m), test_flags=[], record="record", **{"class": "dev"})
    (tmp_path / "queue/active.json").write_text(json.dumps(job), encoding="utf-8")
    active_before = {p.name: p.read_bytes() for p in (m / ".ccting").iterdir()}
    active = make(m, "tingclean")
    assert active.returncode != 0
    assert "not quiesced" in active.stderr
    assert {p.name: p.read_bytes() for p in (m / ".ccting").iterdir()} == active_before
    assert log.read_text().splitlines() == expected_log

    record = {"pid": child.pid, "root": str(n), "mode": "builder", "stateDir": "state"}
    (n / ".ccting/writer.pid").write_text(json.dumps(record), encoding="utf-8")
    foreign_writer_before = {path.name: path.read_bytes() for path in (n / ".ccting").iterdir()}
    foreign_writer = make(n, "tingclean")
    assert foreign_writer.returncode != 0
    assert "not proven" in foreign_writer.stderr
    assert {path.name: path.read_bytes() for path in (n / ".ccting").iterdir()} == foreign_writer_before
    assert log.read_text().splitlines() == expected_log

    replacement_before = {path.name: path.read_bytes() for path in (o / ".ccting").iterdir()}
    replacement_bytes = (tmp_path / "foreign.db").read_bytes()
    replaced = make(o, "tingclean")
    assert replaced.returncode != 0
    assert "changed" in replaced.stderr or "replaced" in replaced.stderr
    assert "no longer registered" in replaced.stderr and "ccting project register" in replaced.stderr
    assert (o / ".ccting/ccting.db").read_bytes() == replacement_bytes
    assert (o / ".ccting/.gitignore").read_bytes() == replacement_before[".gitignore"]
    expected_log.extend(["project list --json", f"project remove {o}"])
    assert log.read_text().splitlines() == expected_log

    new_file_before = {path.name: path.read_bytes() for path in (p / ".ccting").iterdir()}
    new_file = make(p, "tingclean")
    assert new_file.returncode != 0
    assert "new file" in new_file.stderr
    assert "no longer registered" in new_file.stderr and "ccting project register" in new_file.stderr
    assert {name: (p / ".ccting" / name).read_bytes() for name in new_file_before} == new_file_before
    assert (p / ".ccting/ccting.db-wal").read_bytes() == b"appeared"
    expected_log.extend(["project list --json", f"project remove {p}"])
    assert log.read_text().splitlines() == expected_log
