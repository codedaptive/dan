# codechi:test zut
import pytest

from dan.model.process import Result
from dan.zone.cmd_tingclean import cmd_tingclean


@pytest.mark.parametrize(
    "case, exit_code, call_count",
    [
        pytest.param("indexed", 0, 1, id="indexed"),
        pytest.param("alternate", 0, 1, id="ccting-dir"),
        pytest.param("absent", 0, 0, id="no-index-folder"),
        pytest.param("missing-db", 0, 0, id="no-index-db"),
        pytest.param("linked", 2, 0, id="linked-index"),
        pytest.param("foreign", 2, 0, id="foreign-entry"),
        pytest.param("held", 2, 1, id="held-index"),
        pytest.param("repeat", 0, 1, id="repeat"),
    ],
)
def test_cmd_tingclean(zone_ports, tmp_path, capsys, case, exit_code, call_count):
    files = zone_ports.files
    root = tmp_path
    index = root / (".alt" if case == "alternate" else ".ccting")
    if case == "alternate":
        zone_ports.env["CCTING_DIR"] = ".alt"

    target = root / "index-target" if case == "linked" else index
    if case != "absent":
        files.ensure_folder(target)
    if case not in ("absent", "missing-db"):
        for name, text in {
            "ccting.db": "ab",
            "ccting.db-wal": "cde",
            ".gitignore": "fg",
            "writer.pid": "hi",
        }.items():
            files.write_text(target / name, text)
    if case == "missing-db":
        files.write_text(index / ".gitignore", "keep")
    if case == "linked":
        files.symlink(index, target)
    if case == "foreign":
        files.write_text(index / "notes.txt", "keep")

    calls = []

    def stand_in(invocation):
        calls.append(invocation)
        if case == "held":
            output = f"the index of {root} is held by a live writer (pid 7)\nsecond line\n"
            return 0, Result(1, stdout=output.encode())
        files.remove_tree(index)
        return 0, Result(0)

    zone_ports.proc.programs["ccting"] = stand_in
    assert cmd_tingclean([str(root)], ports=zone_ports) == exit_code
    output = capsys.readouterr()
    assert len(calls) == call_count
    if calls:
        assert calls[0].argv == ("ccting", "uninit", str(root))
        assert calls[0].cwd == str(root)
        assert calls[0].stdin == b"y\n"
        assert "--force" not in calls[0].argv
        assert "-f" not in calls[0].argv

    if case in ("indexed", "alternate", "repeat"):
        assert "tingclean: freed 9 bytes" in output.out.splitlines()
    elif case in ("absent", "missing-db"):
        assert "tingclean: no index" in output.out.splitlines()
    elif case == "held":
        assert output.err.splitlines() == [
            f"tingclean: REFUSED: the index of {root} is held by a live writer (pid 7)"
        ]
        assert files.read_text(index / "ccting.db") == "ab"
        assert files.read_text(index / "ccting.db-wal") == "cde"
        assert files.read_text(index / ".gitignore") == "fg"
        assert files.read_text(index / "writer.pid") == "hi"
    else:
        assert any(line.startswith("tingclean: REFUSED:") for line in output.err.splitlines())
        if case == "foreign":
            assert any(line.startswith("tingclean: REFUSED:") and "notes.txt" in line
                       for line in output.err.splitlines())
            assert files.read_text(index / "notes.txt") == "keep"
        else:
            assert files.is_link(index)
            assert files.read_text(target / "ccting.db") == "ab"
            assert files.read_text(target / "ccting.db-wal") == "cde"
            assert files.read_text(target / ".gitignore") == "fg"
            assert files.read_text(target / "writer.pid") == "hi"

    if case == "repeat":
        assert cmd_tingclean([str(root)], ports=zone_ports) == 0
        assert "tingclean: no index" in capsys.readouterr().out.splitlines()
        assert len(calls) == 1
