# codechi:test zut
"""Only specified regular files in this checkout's Ting index are disposable."""
import json

import pytest

from dan.model.process import Result
from dan.testing.zone import Checkout, fake_tree
from dan.zone.cmd_tingclean import cmd_tingclean


@pytest.mark.parametrize("case", [
    "absent-index",
    "dead-writer",
    "live-writer",
    "foreign-writer", "foreign-dead-writer",
    "second-run",
    "remove-fails",
    "git-root",
    "symlinked-index",
    "unresolved-root",
    "unreadable-writer",
    "writer-becomes-unreadable",
    "plain-gitignore",
    "idle-ting",
    "idle-remove-fails",
    "idle-foreign-schema",
    "idle-sqlite-fails",
    "idle-held",
    "idle-lsof-unknown",
    "base-clone",
    "base-clone-no-index",
    "writer-no-db",
    "db-symlink",
    "dirty",
    "active-job",
    "active-job-alias",
    "registered-alias",
    "unregistered",
    "near-match",
    "parent-only",
    "list-fails",
    "list-malformed",
    "reopen-writer",
    "reopen-held",
    "writer-foreign-schema",
    "replace-during-remove",
    "new-file-during-remove",
    "schema-after-remove",
    "changed-during-remove",
])
def test_cmd_tingclean(zone_ports, tmp_path, case):
    p = zone_ports
    root = tmp_path
    index = root / ".ccting"
    p.env["CODETEAM_CCTING"] = "ting-stub"
    p.env["CODETEAM_QUEUE_DIR"] = str(root.parent / (root.name + "-queue"))
    calls = []
    ting_ignore = "# Ting data files — local to each machine, not for committing; `*` ignores this folder, this file included.\n*\n"

    def ting(call):
        calls.append(call.argv)
        if call.argv[1:] == ("project", "list", "--json"):
            if case == "list-fails":
                return 0, Result(1, stderr=b"list failed")
            if case == "list-malformed":
                return 0, Result(0, stdout=b"not json")
            roots = {"unregistered": [], "near-match": [str(root) + "-x"], "parent-only": [str(root.parent)],
                     "registered-alias": [str(root / "root-link")]}
            return 0, Result(0, stdout=json.dumps({"projects": [{"root": r} for r in roots.get(case, [str(root)])]}).encode())
        if case == "writer-becomes-unreadable":
            p.files.write(index / "writer.pid", "garbage")
        if case == "reopen-writer":
            p.files.write(index / "writer.pid", json.dumps({"pid": pid, "root": str(root)}))
        if case == "replace-during-remove":
            p.files.remove(index / "ccting.db")
            p.files.write_atomic(index / "ccting.db", "replacement")
        if case == "new-file-during-remove":
            p.files.write(index / "ccting.db-wal", "new")
        if case == "changed-during-remove":
            p.files.write(index / "ccting.db-shm", "mutated")
        return 0, Result(1, stderr=b"remove failed deliberately") if case in ("remove-fails", "idle-remove-fails") else Result(0)

    def lsof(call):
        calls.append(call.argv)
        if case == "idle-held" or (case == "reopen-held" and ("ting-stub", "project", "remove", str(root)) in calls):
            return 0, Result(0, stdout=b"4242\n")
        if case == "idle-lsof-unknown":
            return 0, Result(1, stderr=b"lsof could not inspect files")
        return 0, Result(1)

    def sqlite(call):
        calls.append(call.argv)
        if case == "idle-sqlite-fails":
            return 0, Result(1, stderr=b"database error")
        if case in ("idle-foreign-schema", "writer-foreign-schema") or (
            case == "schema-after-remove" and sum(call[0] == "sqlite3" for call in calls) == 2
        ):
            return 0, Result(0, stdout=b"users\n")
        return 0, Result(0, stdout=(b"_storagekit_audit\n_storagekit_blobs\n_storagekit_migrations\n"
                                    b"edge_overrides\nedges\nfiles\nhidden_totals\nname_segment_vocab\nnodes\n"
                                    b"path_tombstones\nproject_metadata\nreference_overrides\nsearch_lengths\n"
                                    b"search_terms\nsynthesis_inputs\nunresolved_refs\n"))

    p.proc.programs.update({"ting-stub": ting, "lsof": lsof, "sqlite3": sqlite})
    pid = 70888
    if case in ("live-writer", "foreign-writer", "reopen-writer"):
        p.proc.programs["writer"] = lambda call: (1000, Result(0))
        pid = p.proc.spawn_detached(["writer"])

    checkout = Checkout(p, {"initial.txt": "x"})
    if case == "symlinked-index":
        fake_tree(p.files, root / "external", {"ccting.db": "protected"})
        p.files.symlink(index, root / "external")
    elif case not in ("absent-index", "base-clone-no-index"):
        writer_root = root / "other" if case in ("foreign-writer", "foreign-dead-writer") else root
        writer = json.dumps({"pid": pid, "mode": "builder", "root": str(writer_root), "stateDir": "state"})
        if case == "unreadable-writer":
            writer = "garbage"
        assert len(writer) <= 512
        fake_tree(p.files, index, {
            "ccting.db": "1234", "ccting.db-wal": "123", "ccting.db-shm": "12",
            "ccting-search-main.db": "12345", "ccting-search-main.db-shm": "123456",
            "ccting-search-main.db-wal": "1234567", "ccting-search-other.db": "other",
            "writer.pid": writer.ljust(512), "ccting-search-main/part": "folder",
            "ccting-search-extra": "extra", "ccting.db.bak": "backup", "notes": "notes",
            ".gitignore": "*" if case == "plain-gitignore" else ting_ignore,
        })
        if case.startswith("idle-") or case == "reopen-writer":
            p.files.remove(index / "writer.pid")
        fake_tree(p.files, root, {"outside-file": "protected"})
        p.files.symlink(index / "ccting-search-link.db", root / "outside-file")
        if case in ("writer-no-db", "db-symlink"):
            p.files.remove(index / "ccting.db")
        if case == "writer-no-db":
            p.files.remove(index / "ccting.db-shm")
        if case == "new-file-during-remove":
            p.files.remove(index / "ccting.db-wal")
        if case == "db-symlink":
            p.files.symlink(index / "ccting.db", root / "outside-file")

    if case == "dirty":
        checkout.write("untracked.txt", "work")
    if case in ("active-job-alias", "registered-alias"):
        p.files.symlink(root / "root-link", root)
    if case in ("active-job", "active-job-alias"):
        job = dict(ticket="active", kind="test", state="running", submitted=1, key="k", command=["test"],
                   worktree=str(root / "root-link" if case == "active-job-alias" else root),
                   test_flags=[], record="record", **{"class": "dev"})
        fake_tree(p.files, p.queue, {"active.json": json.dumps(job)})

    if case == "git-root":
        p.root = root / "elsewhere"
        p.cwd = root / "subfolder"
        fake_tree(p.files, p.root / ".ccting", {"ccting.db": "neighbour"})
    if case == "unresolved-root":
        p.cwd = root.parent / (root.name + "-not-a-repository")
    if case in ("base-clone", "base-clone-no-index"):
        p.git.add_worktree(str(root), str(root.parent / (root.name + "-linked")), "HEAD", detached=True)

    result = checkout.run(cmd_tingclean)
    no_call = ("absent-index", "live-writer", "foreign-writer", "foreign-dead-writer", "symlinked-index",
               "unresolved-root", "base-clone-no-index", "unreadable-writer", "plain-gitignore", "writer-no-db", "db-symlink")
    idle = case.startswith("idle-") or case == "reopen-writer"
    expected_calls = []
    lsof_argv = ("lsof", "-t", "--", str(index / "ccting.db"), str(index / "ccting.db-shm"),
                 str(index / "ccting.db-wal"))
    schema_argv = ("sqlite3", f"file:{index / 'ccting.db'}?mode=ro&immutable=1",
                   "select name from sqlite_master where type='table'")
    if case not in no_call:
        before_lsof = lsof_argv[:-1] if case == "new-file-during-remove" else lsof_argv
        expected_calls.append(before_lsof if idle else (*before_lsof, str(index / "writer.pid")))
        if case not in ("idle-held", "idle-lsof-unknown"):
            expected_calls.append(schema_argv)
        if case not in ("idle-held", "idle-lsof-unknown", "idle-foreign-schema", "idle-sqlite-fails", "writer-foreign-schema",
                        "base-clone", "dirty", "active-job", "active-job-alias"):
            expected_calls.append(("ting-stub", "project", "list", "--json"))
            if case not in ("unregistered", "near-match", "parent-only", "list-fails", "list-malformed"):
                expected_calls.append(("ting-stub", "project", "remove", str(root)))
                if case not in ("remove-fails", "idle-remove-fails", "writer-becomes-unreadable", "reopen-writer"):
                    expected_calls.append(lsof_argv if idle else (*lsof_argv, str(index / "writer.pid")))
                    if case != "reopen-held":
                        expected_calls.append(schema_argv)
    assert calls == expected_calls
    if case in ("live-writer", "remove-fails", "symlinked-index", "unresolved-root", "unreadable-writer", "base-clone",
                "foreign-writer", "foreign-dead-writer", "writer-becomes-unreadable", "plain-gitignore", "idle-foreign-schema",
                "idle-sqlite-fails", "idle-held", "idle-lsof-unknown", "idle-remove-fails", "writer-no-db",
                "db-symlink", "dirty", "active-job", "active-job-alias", "unregistered", "near-match", "parent-only", "list-fails",
                "list-malformed", "reopen-writer", "reopen-held", "writer-foreign-schema", "replace-during-remove",
                "new-file-during-remove", "schema-after-remove", "changed-during-remove"):
        assert result.returncode != 0
        if case in ("live-writer", "foreign-writer"):
            assert "live writer" in result.stderr and str(pid) in result.stderr
            assert "no longer registered" not in result.stderr
            assert p.proc.pid_alive(pid)
        elif case in ("remove-fails", "idle-remove-fails"):
            assert "remove failed deliberately" in result.stderr
        elif case == "symlinked-index":
            assert str(index) in result.stderr
        elif case == "unresolved-root":
            assert "no repository" in result.stderr
        elif case in ("unreadable-writer", "foreign-dead-writer", "plain-gitignore", "idle-foreign-schema", "idle-sqlite-fails",
                      "writer-no-db", "db-symlink", "writer-foreign-schema"):
            assert "not proven" in result.stderr
        elif case in ("dirty", "active-job", "active-job-alias"):
            assert "not quiesced" in result.stderr
        elif case in ("unregistered", "near-match", "parent-only"):
            assert "not registered" in result.stderr
        elif case in ("list-fails", "list-malformed"):
            assert "cannot tell" in result.stderr
        elif case in ("reopen-writer", "reopen-held"):
            assert "reopened" in result.stderr
        elif case == "new-file-during-remove":
            assert "new file" in result.stderr
        elif case in ("replace-during-remove", "changed-during-remove"):
            assert "changed" in result.stderr
        elif case == "schema-after-remove":
            assert "replaced" in result.stderr
        elif case == "idle-held":
            assert "open" in result.stderr
        elif case == "idle-lsof-unknown":
            assert "cannot tell" in result.stderr
        elif case == "writer-becomes-unreadable":
            assert str(index / "writer.pid") in result.stderr and "cannot tell" in result.stderr
        else:
            assert str(root) in result.stderr
        if case in ("writer-becomes-unreadable", "reopen-writer", "reopen-held", "replace-during-remove",
                    "new-file-during-remove", "schema-after-remove", "changed-during-remove"):
            assert "no longer registered" in result.stderr
            assert "register it again with the kind and base it had" in result.stderr
    else:
        assert result.returncode == 0
        expected_bytes = 0 if case in ("absent-index", "base-clone-no-index") else 9 if case == "idle-ting" else 521
        assert result.stdout.strip() == f"tingclean: {expected_bytes} bytes reclaimed from {index}"
        if case == "base-clone-no-index":
            assert result.stdout == f"tingclean: 0 bytes reclaimed from {index}\n"
            assert not p.files.exists(index)

    if case == "symlinked-index":
        assert p.files.is_link(index)
        assert p.files.read_text(root / "external/ccting.db") == "protected"
    elif case not in ("absent-index", "base-clone-no-index"):
        for name, content in ((".gitignore", "*" if case == "plain-gitignore" else ting_ignore),
                              ("notes", "notes"), ("ccting.db.bak", "backup"), ("ccting-search-extra", "extra"),
                              ("ccting-search-main/part", "folder"), ("ccting-search-main.db", "12345"),
                              ("ccting-search-main.db-shm", "123456"), ("ccting-search-main.db-wal", "1234567"),
                              ("ccting-search-other.db", "other")):
            assert p.files.read_text(index / name) == content
        assert p.files.is_link(index / "ccting-search-link.db")
        assert p.files.link_target(index / "ccting-search-link.db") == str(root / "outside-file")
        assert p.files.read_text(root / "outside-file") == "protected"
        kept = case in ("live-writer", "foreign-writer", "foreign-dead-writer", "remove-fails", "unresolved-root", "unreadable-writer",
                        "base-clone", "writer-becomes-unreadable", "plain-gitignore", "idle-foreign-schema",
                        "idle-sqlite-fails", "idle-held", "idle-lsof-unknown", "idle-remove-fails", "writer-no-db",
                        "db-symlink", "dirty", "active-job", "active-job-alias", "unregistered", "near-match", "parent-only", "list-fails",
                        "list-malformed", "reopen-writer", "reopen-held", "writer-foreign-schema", "replace-during-remove",
                        "new-file-during-remove", "schema-after-remove", "changed-during-remove")
        for name, content in (("ccting.db", "1234"), ("ccting.db-wal", "123"), ("ccting.db-shm", "12")):
            if name == "ccting.db-shm" and case == "writer-no-db":
                assert not p.files.exists(index / name)
                continue
            if name == "ccting.db" and case in ("writer-no-db", "db-symlink"):
                assert p.files.is_link(index / name) is (case == "db-symlink")
                assert p.files.exists(index / name) is (case == "db-symlink")
                continue
            assert p.files.exists(index / name) is kept
            if kept:
                if case == "replace-during-remove" and name == "ccting.db":
                    content = "replacement"
                if case == "new-file-during-remove" and name == "ccting.db-wal":
                    content = "new"
                if case == "changed-during-remove" and name == "ccting.db-shm":
                    content = "mutated"
                assert p.files.read_text(index / name) == content
        assert p.files.exists(index / "writer.pid") is (kept and (not idle or case == "reopen-writer"))
        if kept and not idle:
            expected_writer = "garbage" if case == "writer-becomes-unreadable" else writer.ljust(512)
            assert p.files.read_text(index / "writer.pid") == expected_writer
        if case == "reopen-writer":
            assert json.loads(p.files.read_text(index / "writer.pid")) == {"pid": pid, "root": str(root)}
            assert p.proc.pid_alive(pid)

    if case == "foreign-writer":
        assert p.proc.pid_alive(pid)
    if case == "git-root":
        assert p.files.read_text(p.root / ".ccting/ccting.db") == "neighbour"
    if case == "second-run":
        result = checkout.run(cmd_tingclean)
        assert result.returncode == 0
        assert result.stdout.strip() == f"tingclean: 0 bytes reclaimed from {index}"
        assert calls == expected_calls
