import json
from pathlib import Path
import shlex


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def pretool_docs_files(run_hook, docs_team, tmp_path, session, tool, path, command, kind, docs, expected, workshop, tokens=None):
    home, team, repo, folder, sandbox, env = docs_team(tmp_path, session, kind, docs, workshop)
    env.pop("X", None)
    env.pop("UNSET_N", None)
    if path in {"notes", "drafts", "tools", "longs"}:
        (folder / path).mkdir()
        (folder / path / {"notes": "interface.md", "drafts": "spec.md", "tools": "spec_notes.py",
                        "longs": "\u017fpec.md"}[path]).write_text("base\n")
    if path == "holder":
        (folder / "holder" / "specs").mkdir(parents=True)
    if path == "lib/interface.py":
        (folder / "lib").mkdir(exist_ok=True)
        (folder / path).write_text("pass\n")
    (home / "src").mkdir()
    for name in ("INTERFACE.md", "SPEC.md"):
        (home / "src" / name).write_text("base\n")
    (home / "src" / "spec.sed").write_text("w zone/docs/SPEC.md\n")
    (home / "src" / "semicolon.sed").write_text("s/a;b/c/w zone/docs/SPEC.md\n")
    (home / "src" / "plain.sed").write_text("p\n")
    original_command = command
    for name in ("g.sed", "x.sed"):
        if name in original_command:
            (folder / name).write_text("p\n")
    if "g.awk" in original_command:
        (folder / "g.awk").write_text("{print}\n")
    command = command.replace("{diff}", shlex.quote(str(home / "outside/fix.diff")))
    command = command.replace("{spec_diff}", shlex.quote(str(home / "outside/spec.diff")))
    command = command.replace("{interface_diff}", shlex.quote(str(home / "outside/interface.diff")))
    command = command.replace("{folder}", shlex.quote(str(folder)))
    command = command.replace("{folder_glob}", str(folder)[:-1] + "?")
    command = command.replace("{main}", shlex.quote(str(repo)))
    command = command.replace("{sandbox}", shlex.quote(str(sandbox)))
    command = command.replace("{outside}", shlex.quote(str(home / "outside")))
    command = command.replace("{src}", shlex.quote(str(home / "src")))
    command = command.replace("{sed_script}", shlex.quote(str(home / "src" / "spec.sed")))
    command = command.replace("{sed_semicolon}", shlex.quote(str(home / "src" / "semicolon.sed")))
    command = command.replace("{sed_plain}", shlex.quote(str(home / "src" / "plain.sed")))
    target = folder / path
    if command == "git-add":
        target.write_text("changed\n")
        tool_input = {"command": f"git add {shlex.quote(path)}"}
    elif command == "tee":
        tool_input = {"command": f"tee {shlex.quote(str(target))}"}
    elif tool == "Bash":
        tool_input = {"command": command}
    else:
        tool_input = {"file_path": str(target)}
    cwd = home / "outside" if kind == "outside" else folder
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=cwd)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 0:
        assert result.stderr == ""
    else:
        if tokens is not None and expected == 2:
            assert tokens[original_command] in result.stderr
        if tool != "Bash" or command in ("git-add", "tee"):
            assert (path if command == "git-add" else str(target)) in result.stderr
        if session == "Docs" and original_command in (
            'cd "~/x" && echo x > INTERFACE.md',
            'cd "$X" && echo x > INTERFACE.md',
            "echo x > $X/INTERFACE.md",
            "echo x > {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}INTERFACE.md",
            "echo x > {a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}{a,b}interface.md",
            'cd "$X" && cp /tmp/INTERFACE.md .',
            'cd "$X" && echo x > interface.md',
            'cd "$X" && echo x > Interface.MD',
            'cd "$X" && echo x > interfaces.md',
            "echo x > zone/docs/$UNSET_N",
            "cp /tmp/SPEC.md zone/docs/$UNSET_N",
            'cd "$X" && cp {src}/INTER*.md .',
            'cd "$X" && cp /tmp/$UNSET_N .',
            'cd "$X" && cp /tmp/{I,}NTERFACE.md .',
            'cd "$X" && cp INTER*.md .',
        ):
            assert "cannot resolve" in result.stderr
        if original_command == "cd zone/docs && cp {src}/INTER*.md .":
            assert "is a protected request file" in result.stderr
        if "{interface_diff}" in original_command:
            assert "INTERFACE.md" in result.stderr
            assert "cannot read the diff" not in result.stderr
        if any(word in original_command for word in ("{folder_glob}", " ~- ", " ~+ ", " ~1 ", "--work-tree=$UNSET_X")):
            assert "unknown folder" in result.stderr
            assert "run it from a literal folder" in result.stderr
        elif original_command.startswith(("python3", "node", "awk", "perl -e")):
            assert "is a protected request file" in result.stderr
        elif "git apply -p $UNSET_X" in command:
            assert "a strip count the guard cannot know" in result.stderr
            assert "use a literal strip count" in result.stderr
        elif ("<<'EOF'" in command and "$UNSET_X" not in command) or "<<<" in command or command.startswith("cat /tmp/nonexistent"):
            assert "cannot read the diff" in result.stderr
        elif command == "patch -p1 -i $UNSET_X":
            assert "cannot judge `$UNSET_X`" in result.stderr
        unread = "cannot read the diff" in result.stderr
        assert ("only the designer is exempt from diff inspection" in result.stderr) == unread
        assert len(result.stderr.splitlines()) == 1
