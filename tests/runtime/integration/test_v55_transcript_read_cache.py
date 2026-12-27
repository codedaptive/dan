# codechi:test zit
import errno
import json

import pytest


@pytest.mark.parametrize("case,expected_reads", [
    ("unchanged", 1),
    ("changed", 2),
    ("child-changed", 2),
    ("same-size", 2),
    ("same-mtime", 2),
    ("unreadable", 1),
], ids=["unchanged", "changed", "child-changed", "same-size", "same-mtime", "unreadable"])
def test_helper_state_read_cache(runtime_session, watch_transcript, monkeypatch, case, expected_reads):
    files = runtime_session.ports.files
    parent = watch_transcript.build("child-answer" if case == "child-changed" else "command", files)
    target = parent.with_name("agent-child456.jsonl") if case == "child-changed" else parent
    reads = []
    read_text = files.read_text

    def count_reads(path, *, errors="strict"):
        if path == target:
            reads.append(path)
        return read_text(path, errors=errors)

    monkeypatch.setattr(files, "read_text", count_reads)
    first = runtime_session.helper_state(parent)
    assert first[0] == "blocked"
    if case != "child-changed":
        assert first == ("blocked", "Bash `echo hello`", "2026-01-01T00:00:01.000Z")
    if case in ("changed", "child-changed", "same-mtime"):
        before = files.info(target)
        handback = {
            "type": "assistant", "timestamp": "2026-01-01T00:00:04.000Z",
            "message": {"role": "assistant", "content": [{
                "type": "tool_use", "id": "toolu_H", "name": "SubagentHandback",
                "input": {"message": "finished"},
            }]},
        }
        if case == "same-mtime":
            runtime_session.ports.clock.sleep(1)
        files.append(target, json.dumps(handback) + "\n")
        if case == "same-mtime":
            files.set_times_ns(target, before.atime_ns, before.mtime_ns)
            assert files.info(target).mtime_ns == before.mtime_ns
        assert files.info(target).size > before.size
    elif case == "same-size":
        before = files.info(target)
        content = read_text(target).replace("echo hello", "echo world")
        runtime_session.ports.clock.sleep(1)
        files.write_text(target, content)
        after = files.info(target)
        assert after.size == before.size
        assert after.mtime_ns != before.mtime_ns
    elif case == "unreadable":
        info = files.info

        def denied(path, *, follow=True):
            if path == target:
                raise OSError(errno.EACCES, "permission denied")
            return info(path, follow=follow)

        monkeypatch.setattr(files, "info", denied)
    second = runtime_session.helper_state(parent)
    if case == "unchanged":
        assert second == first
    elif case in ("changed", "same-mtime"):
        assert second == ("handed back", "finished", "2026-01-01T00:00:04.000Z")
    elif case == "same-size":
        assert second == ("blocked", "Bash `echo world`", "2026-01-01T00:00:01.000Z")
    elif case == "unreadable":
        assert second == ("quiet", "no entry yet", "")
    else:
        assert second == ("handed back", "done", "2026-01-01T00:00:03.000Z")
    assert len(reads) == expected_reads


def test_records_of_evicts_oldest_at_capacity(runtime_session, tmp_path, monkeypatch):
    files = runtime_session.ports.files
    paths = [tmp_path / f"transcript-{i}.jsonl" for i in range(257)]
    for path in paths:
        files.write_text(path, '{"type":"user"}\n')

    reads = []
    read_text = files.read_text

    def count_reads(path, *, errors="strict"):
        reads.append(path)
        return read_text(path, errors=errors)

    monkeypatch.setattr(files, "read_text", count_reads)
    for path in paths[:256]:
        runtime_session.records_of(path)
    runtime_session.records_of(paths[0])
    runtime_session.records_of(paths[256])
    runtime_session.records_of(paths[1])
    runtime_session.records_of(paths[256])

    assert reads.count(paths[0]) == 1
    assert reads.count(paths[1]) == 2
    assert reads.count(paths[256]) == 1
