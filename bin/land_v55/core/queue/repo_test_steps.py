# repo_test_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def repo_test_steps(tree: str | Path, folder: str, group: str, cls: str, zone_tool: str,
                    files: list[str] | None = None, docs: tuple[str, ...] = (".md",)) -> list[tuple[str, str]]:
    """One queued step that runs the folder's top-level .py and .sh scripts (the pytest ones through pytest). files,
    what the landing changed, keeps only the scripts that reach a changed file (reaching_tests; D491): a narrowed set
    names its pytest files instead of the folder, and its record key ends ` only=<names>`; no script reaching one, no
    step. None, or a selection of every script, runs the whole folder."""
    path = Path(tree) / folder
    if not path.is_dir():
        return []
    scripts = sorted(p.name for p in [*path.glob("*.py"), *path.glob("*.sh")]
                     if p.is_file() and p.name not in ("conftest.py", "__init__.py"))
    selected = None if files is None else reaching_tests(tree, folder, files, docs)
    chosen = scripts if selected is None else [name for name in scripts if str(Path(folder) / name) in selected]
    narrowed = chosen != scripts
    pytest_files = [name for name in chosen
                    if fnmatch.fnmatch(name, "test_*.py") or fnmatch.fnmatch(name, "*_test.py")]
    pytest_args = " ".join(shlex.quote(str(Path(folder) / name)) for name in pytest_files) if narrowed \
        else shlex.quote(folder)
    commands = [f"python3 -m pytest -q {pytest_args}"] if pytest_files else []
    commands.extend(f"{'python3' if name.endswith('.py') else 'sh'} {shlex.quote(str(Path(folder) / name))}"
                    for name in chosen if name not in pytest_files)
    if not commands:
        return []
    # Keep running after a failure so one folder's record covers every runnable test.
    inner = "rc=0; " + "; ".join(f"{command} || rc=1" for command in commands) + "; exit $rc"
    key = f"repo {folder} test-group={group}" + (f" only={','.join(chosen)}" if narrowed else "")
    return [(f"{group} tests ({folder})", f"{shlex.quote(zone_tool)} job submit --class {cls} --wait 0 --key "
             f"{shlex.quote(key)} -- sh -c {shlex.quote(inner)}")]
