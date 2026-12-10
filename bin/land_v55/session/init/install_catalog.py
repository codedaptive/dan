from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def install_catalog(t) -> None:
    """Build and install the team's agents from the catalog (new-team.md step 8): generate.py <product> --install
    <worktree_root>, the generator whose install codeteam-check-team checks. Hand copies drift and miss fixes, so init
    runs the generator itself; a missing generator or a failed run stops init with the command to run."""
    generator = host.Path.home() / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
    stem = t.manifest.stem
    run = f"run: python3 -I {generator} {stem} --install {t.root}"
    if not generator.exists():
        host.sys.exit(f"step 8, agents: no catalog generator at {generator}; {run}")
    r = host.subprocess.run([host.sys.executable, "-I", str(generator), stem, "--install", str(t.root)],
                            capture_output=True, text=True)
    if r.returncode != 0:
        last = next((l.strip() for l in reversed(f"{r.stdout}\n{r.stderr}".splitlines()) if l.strip()), "")
        host.sys.exit(f"step 8, agents: generate.py failed; {run} ({last})")
    host.say_line(f"agents: generate.py {stem} --install {t.root}: done")
