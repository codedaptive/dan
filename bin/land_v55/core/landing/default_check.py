# default_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def default_check(team, lt):
    """The tree's type check: make check, cargo check or swift build, else codeteam-land's tool-check for Python, else
    ""."""
    p = Path(lt)
    if run(lt, "make", "-n", "check", check=False).returncode == 0:
        return "make --no-print-directory check"
    if (p / "Cargo.toml").exists():
        return "cargo check --workspace --all-targets"
    if (p / "Package.swift").exists():
        return "swift build --build-tests"
    if list(p.glob("**/*.py"))[:1]:
        return f"{shlex.quote(str(HERE / 'codeteam-land'))} {shlex.quote(str(team.manifest))} tool-check"
    return ""
