"""Stub ccting, env and checkout builders for the tingclean integration tests, and the literal-pathspec snapshot checkout."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest


class TingcleanFixture:
    ting_ignore = "# Ting data files — local to each machine, not for committing; `*` ignores this folder, this file included.\n*\n".encode()
    tables = ("_storagekit_audit", "_storagekit_blobs", "_storagekit_migrations", "edge_overrides", "edges", "files",
              "hidden_totals", "name_segment_vocab", "nodes", "path_tombstones", "project_metadata",
              "reference_overrides", "search_lengths", "search_terms", "synthesis_inputs", "unresolved_refs")

    def __init__(self, tmp_path):
        self.repo = Path(__file__).resolve().parents[3]
        self.tmp_path = tmp_path
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.log = tmp_path / "ccting.log"
        self.log.touch()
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
        self.env = {
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.home), "TMPDIR": str(tmp_path),
            "CODETEAM_CCTING": str(stub), "TING_LOG": str(self.log), "CODETEAM_QUEUE_DIR": str(tmp_path / "queue"),
            "TING_PROJECTS": str(tmp_path / "projects.json"), "TING_REOPEN_ROOT": str(tmp_path / "J"),
            "TING_REOPEN_RECORD": str(tmp_path / "reopen.json"), "TING_REPLACE_ROOT": str(tmp_path / "O"),
            "TING_FOREIGN_DB": str(tmp_path / "foreign.db"), "TING_NEW_FILE_ROOT": str(tmp_path / "P"),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }
        assert not {"MAKEFILES", "CODETEAM_HOME", "ZONE_TOOL", "PYTHONPATH"} & self.env.keys()
        (tmp_path / "queue").mkdir()
        self.dead = subprocess.Popen([sys.executable, "-c", "pass"], env=self.env)
        assert self.dead.wait(timeout=20) == 0

    def checkouts(self, *names):
        paths = [self.tmp_path / name for name in names]
        for checkout in paths:
            checkout.mkdir()
            subprocess.run(["git", "init", "-q", str(checkout)], env=self.env, check=True, capture_output=True, timeout=20)
            (checkout / ".gitignore").write_text("/.ccting/\n/target/\n/subfolder/\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(checkout), "add", ".gitignore"], env=self.env, check=True, capture_output=True, timeout=20)
            subprocess.run(["git", "-C", str(checkout), "commit", "-qm", "fixture"], env=self.env, check=True, capture_output=True, timeout=20)
        return paths

    def register(self, *roots):
        (self.tmp_path / "projects.json").write_text(json.dumps({"projects": [{"root": str(path)} for path in roots]}))

    def database(self, path, names):
        db = sqlite3.connect(path)
        for name in names:
            db.execute(f'CREATE TABLE "{name}" (id INTEGER)')
        db.commit()
        db.close()

    def write_writer(self, checkout):
        writer = json.dumps({"pid": self.dead.pid, "mode": "builder", "root": str(checkout), "stateDir": "state"})
        assert len(writer) <= 512
        (checkout / ".ccting/writer.pid").write_text(writer.ljust(512), encoding="utf-8")

    def make(self, checkout, target, *, from_outside=False):
        return subprocess.run(
            ["make", *(["-C", str(checkout)] if from_outside else []), "-f", str(self.repo / "zone/zone.mk"), target],
            cwd=self.tmp_path if from_outside else checkout, env=self.env, capture_output=True, text=True, timeout=20,
        )


@pytest.fixture
def tingclean(tmp_path):
    return TingcleanFixture(tmp_path)


@pytest.fixture
def core_checkouts(tingclean):
    tmp_path, ting_ignore = tingclean.tmp_path, tingclean.ting_ignore
    checkouts = tingclean.checkouts("A", "B", "C", "D", "E", "F")
    a, b, c, d, e, f = checkouts
    tingclean.register(a, e)
    for checkout in (a, b):
        index = checkout / ".ccting"
        index.mkdir()
        tingclean.write_writer(checkout)
        tingclean.database(index / "ccting.db", tingclean.tables)
        (index / "ccting.db-wal").write_bytes(b"123")
        (index / ".gitignore").write_bytes(ting_ignore)
    (a / ".ccting/ccting-search-other.db").write_bytes(b"search kept")
    (f / ".ccting").mkdir()
    (f / ".ccting/ccting.db").write_bytes(b"foreign db")
    (f / ".ccting/ccting-search-other.db").write_bytes(b"foreign search")
    (f / ".ccting/.gitignore").write_bytes(b"*")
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
    state = tingclean.home / ".local/state/ccting"
    state.mkdir(parents=True)
    (state / "state").write_bytes(b"home")
    return checkouts


@pytest.fixture
def guard_checkouts(tingclean):
    checkouts = tingclean.checkouts("G", "H", "I", "J", "K", "L", "M", "N", "O", "P")
    g, h, i, j, k, l, m, n, o, p = checkouts
    tingclean.register(h, j, l, m, n, o, p)
    for checkout, names in ((g, ("users",)), (h, tingclean.tables), (i, tingclean.tables), (j, tingclean.tables),
                            (k, tingclean.tables), (l, tingclean.tables), (m, tingclean.tables), (n, ("users",)),
                            (o, tingclean.tables), (p, tingclean.tables)):
        (checkout / ".ccting").mkdir()
        (checkout / ".ccting/.gitignore").write_bytes(tingclean.ting_ignore)
        tingclean.database(checkout / ".ccting/ccting.db", names)
    tingclean.database(tingclean.tmp_path / "foreign.db", ("users",))
    return checkouts


@pytest.fixture
def literal_pathspec_checkout(tmp_path, monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.delenv("ZONE_HASH_IGNORE", raising=False)
    for name, value in {
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }.items():
        monkeypatch.setenv(name, value)
    checkout = tmp_path / "literal-pathspec"
    checkout.mkdir()
    monkeypatch.chdir(checkout)
    (checkout / "Package.resolved").write_text("committed\n", encoding="utf-8")
    (checkout / "other.txt").write_text("other\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "."), ("commit", "-qm", "fixture")):
        subprocess.run(["git", *args], check=True, capture_output=True, timeout=20)
    head_tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True, timeout=20).strip()
    return checkout, head_tree
