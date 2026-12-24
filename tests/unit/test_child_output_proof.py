# codechi:test zut
import pytest

from dan.contracts.validation.child_output_proof import child_output_proof


@pytest.mark.parametrize(("output", "valid", "named"), [
    pytest.param("catalog:{outside}/x", False, "{outside}/x", id="colon"),
    pytest.param("file://{outside}/x", False, "{outside}/x", id="file-url"),
    pytest.param("sqlite://localhost{outside}/x", False, "{outside}/x", id="sqlite-localhost"),
    pytest.param("git+file://localhost{outside}/x", False, "{outside}/x", id="git-file-localhost"),
    pytest.param("-c{outside}/x", False, "{outside}/x", id="short-option"),
    pytest.param("'-c{outside}/x'", False, "{outside}/x", id="quoted-short-option"),
    pytest.param("[-c{outside}/x]", False, "{outside}/x", id="bracket-short-option"),
    pytest.param('("-c{outside}/x")', False, "{outside}/x", id="paren-quoted-short-option"),
    pytest.param("=-c{outside}/x", False, "{outside}/x", id="equals-short-option"),
    pytest.param("<{outside}/x>", False, "{outside}/x", id="angle"),
    pytest.param("a|{outside}/x", False, "{outside}/x", id="pipe"),
    pytest.param("cd;{outside}/x", False, "{outside}/x", id="semicolon"),
    pytest.param("`{outside}/x`", False, "{outside}/x", id="backtick"),
    pytest.param("{{{outside}/x}}", False, "{outside}/x", id="brace"),
    pytest.param("--opt-{outside}/x", False, "{outside}/x", id="long-option"),
    pytest.param("catalog at {outside}/Library/Application Support/x", False,
                 "{outside}/Library/Application Support/x", id="outside-mid-line"),
    pytest.param("{root}/a next {outside}/x", False, "{outside}/x", id="outside-after-root-same-line"),
    pytest.param("{root}/a -c{outside}/x", False, "{outside}/x", id="option-after-root"),
    pytest.param("{root}/a:{outside}/x", False, "{outside}/x", id="path-list"),
    pytest.param("{root}:backup", False, "{root}:backup", id="bare-root-colon"),
    pytest.param("{root}. ok", False, "{root}. ok", id="bare-root-period"),
    pytest.param("{root},v", False, "{root},v", id="bare-root-comma"),
    pytest.param("{root} backup/live.db", False, "{root} backup/live.db", id="bare-root-space"),
    pytest.param("{root}/a&&/etc/passwd", False, "/etc/passwd", id="ampersand-in-span"),
    pytest.param("{root}/a*/etc/passwd", False, "/etc/passwd", id="star-in-span"),
    pytest.param("{root}/a#/etc/passwd", False, "/etc/passwd", id="hash-in-span"),
    pytest.param("sqlite://localhost{root}?x", False, "{root}?x", id="sqlite-bare-root"),
    pytest.param("{root}/catalog\nnext {outside}/estate", False, "{outside}/estate", id="outside-next-line"),
    pytest.param("{root}/../outside/x", False, "/../outside/x", id="traversal-under-root"),
    pytest.param("../outside/x", False, "/outside/x", id="relative-leaves-root"),
    pytest.param("databases/x", False, "/x", id="relative-path"),
    pytest.param("no paths here", True, "", id="no-path"),
    pytest.param("Estates (default location {root}/Library/Application Support/com.mootx01.ce/databases):",
                 True, "", id="spaced-scratch-path"),
    pytest.param("  dan-contract (active)  {root}/db/dan-contract", True, "", id="catalog-entry"),
    pytest.param("serving on http://127.0.0.1:54321/mcp", True, "", id="localhost-url"),
    pytest.param("file://{root}/x", True, "", id="file-url-under-root"),
    pytest.param("location {root}/home: ok", True, "", id="root-then-colon"),
    pytest.param("wrote {root}/home.", True, "", id="root-then-period"),
    pytest.param("moved to {root}/home?", True, "", id="root-then-question"),
    pytest.param("made {root}/home!", True, "", id="root-then-bang"),
    pytest.param("{root}/home", True, "", id="root-home"),
    pytest.param("{root}/home/x", True, "", id="root-home-child"),
    pytest.param("sqlite://localhost{root}/db", True, "", id="sqlite-under-root"),
    pytest.param("https://example.com/a/b", True, "", id="https-url"),
    pytest.param("loading... done", True, "", id="ellipsis"),
])
def test_child_output_proof(tmp_path, output, valid, named):
    root = tmp_path / "scratch"
    values = {"root": root, "outside": tmp_path / "outside"}
    if valid:
        assert child_output_proof(root, output.format(**values)) is None
    else:
        with pytest.raises(pytest.fail.Exception) as excinfo:
            child_output_proof(root, output.format(**values))
        assert named.format(**values) in str(excinfo.value)
