# codechi:test zit
"""Make tingclean refuses checkouts it cannot prove are Ting's, idle, registered and unchanged."""
import json
import subprocess
import sys


def test_make_tingclean_guards(tingclean, guard_checkouts):
    tmp_path, log, env, make = tingclean.tmp_path, tingclean.log, tingclean.env, tingclean.make
    ting_ignore, child = tingclean.ting_ignore, tingclean.dead
    g, h, i, j, k, l, m, n, o, p = guard_checkouts

    foreign_db = (g / ".ccting/ccting.db").read_bytes()
    foreign_idle = make(g, "tingclean")
    assert foreign_idle.returncode != 0
    assert "not proven" in foreign_idle.stderr
    assert (g / ".ccting/ccting.db").read_bytes() == foreign_db
    assert (g / ".ccting/.gitignore").read_bytes() == ting_ignore
    assert log.read_text().splitlines() == []

    idle_size = (h / ".ccting/ccting.db").stat().st_size
    idle = make(h, "tingclean")
    assert idle.returncode == 0, idle.stderr
    assert f"tingclean: {idle_size} bytes reclaimed from {h / '.ccting'}" in idle.stdout
    assert not (h / ".ccting/ccting.db").exists()
    assert (h / ".ccting/.gitignore").read_bytes() == ting_ignore
    assert log.read_text().splitlines() == ["project list --json", f"project remove {h}"]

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
        assert log.read_text().splitlines() == ["project list --json", f"project remove {h}"]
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

    expected_log = ["project list --json", f"project remove {h}", "project list --json", f"project remove {j}"]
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
    assert "no longer registered" in replaced.stderr and "register it again" in replaced.stderr
    assert (o / ".ccting/ccting.db").read_bytes() == replacement_bytes
    assert (o / ".ccting/.gitignore").read_bytes() == replacement_before[".gitignore"]
    expected_log.extend(["project list --json", f"project remove {o}"])
    assert log.read_text().splitlines() == expected_log

    new_file_before = {path.name: path.read_bytes() for path in (p / ".ccting").iterdir()}
    new_file = make(p, "tingclean")
    assert new_file.returncode != 0
    assert "new file" in new_file.stderr
    assert "no longer registered" in new_file.stderr and "register it again" in new_file.stderr
    assert {name: (p / ".ccting" / name).read_bytes() for name in new_file_before} == new_file_before
    assert (p / ".ccting/ccting.db-wal").read_bytes() == b"appeared"
    expected_log.extend(["project list --json", f"project remove {p}"])
    assert log.read_text().splitlines() == expected_log
