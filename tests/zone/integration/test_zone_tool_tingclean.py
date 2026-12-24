# codechi:test zit
"""Make cleans build products and checkout indexes independently."""
import json
import os
import subprocess
import sys


def test_make_tingclean_and_clean(tingclean, core_checkouts):
    tmp_path, log, ting_ignore, make = tingclean.tmp_path, tingclean.log, tingclean.ting_ignore, tingclean.make
    a, b, c, d, e, f = core_checkouts
    outside = tmp_path / "outside-file"
    linked_index = tmp_path / "linked-index"
    state = tingclean.home / ".local/state/ccting"
    before_b = {p.name: p.read_bytes() for p in (b / ".ccting").iterdir()}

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
    tingclean.write_writer(e)
    tingclean.database(e / ".ccting/ccting.db", tingclean.tables)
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

    q, = tingclean.checkouts("Q")
    (q / ".ccting").mkdir()
    tingclean.database(q / ".ccting/ccting.db", tingclean.tables)
    (q / ".ccting/.gitignore").write_bytes(ting_ignore)
    tingclean.register(a, e, q)
    registration = (tmp_path / "projects.json").read_bytes()
    holder = subprocess.Popen(
        [sys.executable, "-u", "-c", "import sys; print('ready'); sys.stdin.read()"], env=tingclean.env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        assert holder.stdout.readline().strip() == "ready"
        (q / ".ccting/writer.pid").write_text(json.dumps({"pid": holder.pid, "root": str(q)}), encoding="utf-8")
        before = {path.name: path.read_bytes() for path in (q / ".ccting").iterdir()}
        log_before = log.read_bytes()
        live = make(q, "tingclean")
        assert live.returncode != 0
        assert "live writer" in live.stderr
        assert "no longer registered" not in live.stderr
        assert log.read_bytes() == log_before
        assert (tmp_path / "projects.json").read_bytes() == registration
        assert {path.name: path.read_bytes() for path in (q / ".ccting").iterdir()} == before
    finally:
        holder.terminate()
        holder.communicate(timeout=20)
