from __future__ import annotations

import hashlib
import re
import shlex

from dan.landing.shared.commands import die
from dan.manifest.landing import jin2
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts

from .commands import text_run


def alpha_cfg(ports: LandingPorts, team):
    """The validation tier: [land.alphallm] remotely or [land.validate] locally, defaulting to a local `validate-suite`
    (cmd_validate_suite: the repo's integration and validation folders, each run in place by zone-tool test), or None
    when it lacks a host, path or suite. An unknown `shell` value refuses here, where the tier is read (tier_host)."""
    if jin2(team.m):
        return {"local": True, "path": str(team.repo), "host": "local"}
    a = team.cfg.get("alphallm") or team.cfg.get("validate") or {}
    if not a and "land" in team.m:
        # Keep validation separate from the work order and recheck trees so later landings cannot change its inputs.
        a = {"local": True, "path": str(team.dir / "validate"), "toolchain": ["true"], "steps": True,
             "suite": f"{shlex.quote(ports.python)} {shlex.quote(str(ports.entry))} "
                      f"{shlex.quote(str(team.manifest))} validate-suite"}
    if a.get("local") and not a.get("host"):
        a = {**a, "host": "local"}
    if a.get("local") and a.get("path"):
        a = {**a, "path": ports.files.expanduser(a["path"])}
    tier_host(ports, a)
    if not a.get("host") or not a.get("path") or not a.get("suite"):
        return None
    return a


def tier_host(ports: LandingPorts, a: dict) -> str | None:
    """The prefix that runs a command inside the tier's host shell: `wsl.exe -d <distro> --` for shell = "wsl"
    (distro defaults to Ubuntu-24.04), None for a tier with no shell key. Any other shell value refuses, and so does
    a shell key on a local tier: its push would go through the shell while run_land_check runs natively."""
    if "shell" not in a:
        return None
    if a.get("local"):
        die(ports, f"validation tier {a.get('host')}: a local tier takes no shell (shell {a['shell']!r})")
    if a["shell"] != "wsl":
        die(ports, f"validation tier {a.get('host')}: unknown shell {a['shell']!r} (only \"wsl\" is known)")
    return f"wsl.exe -d {a.get('distro') or 'Ubuntu-24.04'} --"


def toolchain_cmd(a):
    return "; ".join(a.get("toolchain", ["xcodebuild -version", "rustc --version", "python3 --version"]))


def toolchain_fp(ports: LandingPorts, a):
    # A wsl tier (tier_host) runs land-check on another machine, so this Mac's toolchain says nothing about it: its
    # settings pin the fingerprint, which land-check compares with its own (check_at refuses a tier without a pin).
    if tier_host(ports, a) is not None:
        return a["toolchain_fp"]
    # The same PATH order land-check uses on alphallm: rustup's toolchain, then Homebrew.
    path = f"{ports.home / '.cargo' / 'bin'}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    # One stream, stderr into stdout, as land-check hashes `sh -c "$fp_cmd" 2>&1` (problem 8: stdout then stderr
    # never matched a tool that writes to both, such as swift --version).
    r = ports.proc.run(["sh", "-c", toolchain_cmd(a)], capture="merged", stdin=None,
                       env=dict(ports.env, PATH=path + ":" + ports.env.get("PATH", "")))
    return hashlib.sha1(r.stdout).hexdigest()[:16]


_STDIN_EOF = "CODETEAM_STDIN_EOF"


def ssh(ports: LandingPorts, a, cmd, timeout=None, input=None):
    """One command on the validation machine. The time limit is /usr/bin/timeout's, inside codeteam-own, so ssh itself is
    ended at the limit; the caller's own limit, a little longer, is only a backstop. A tier with a shell (tier_host)
    runs `<prefix> bash -l -s` and gets cmd on stdin, with any input carried through _stdin_script."""
    prefix = tier_host(ports, a)
    if prefix is not None:
        cmd, input = f"{prefix} bash -l -s", cmd if input is None else _stdin_script(ports, cmd, input)
    limit = ["/usr/bin/timeout", str(int(timeout))] if timeout else []
    return text_run(ports.proc, [ports.own, *limit, "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o",
                           "ServerAliveInterval=30", a["host"], cmd], input=input,
                          timeout=timeout + 60 if timeout else None)


def _stdin_script(ports: LandingPorts, cmd, input):
    """A script that writes input to a temp file through a quoted here-doc, runs cmd with that file as its stdin, and
    exits with cmd's code: the shell reads the script on its own stdin, so cmd cannot read input from there."""
    if _STDIN_EOF in input.splitlines():
        die(ports, f"ssh input holds the here-doc delimiter line {_STDIN_EOF}")
    body = input if not input or input.endswith("\n") else input + "\n"
    return (f"f=$(mktemp) || exit 1\ncat > \"$f\" <<'{_STDIN_EOF}'\n{body}{_STDIN_EOF}\n{{ {cmd}; }} < \"$f\"\n"
            "rc=$?\nrm -f \"$f\"\nexit $rc\n")


def probed_toolchain_fp(ports: LandingPorts, a: dict) -> str | None:
    """The tier's toolchain fingerprint, hashed on the tier from its clone the way the installed land-check does
    (run_land_check cds there, and a rust-toolchain or .python-version file can change the answer), or None when the
    clone is missing, ssh fails or it answers anything but 16 hex characters. The PATH and pipeline must stay in step
    with remote_check.py:17-18 (REMOTE_CHECK's `export PATH=...` and `got=...` lines), or the fingerprint it names
    would never match the one land-check computes."""
    cmd = (f"cd {clone_shell_path(a['path'])} || exit 1\n"
           'export PATH="$HOME/.cargo/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:'
           '/sbin:$PATH"\n'
           f"sh -c {shlex.quote(toolchain_cmd(a))} 2>&1 | shasum | cut -c1-16")
    try:
        r = ssh(ports, a, cmd, timeout=60)
    except (OSError, ProcessError):
        return None
    fp = r.stdout.strip()
    return fp if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{16}", fp) else None


def clone_shell_path(path: str) -> str:
    # Remote manifests use ~/...; quote the suffix without suppressing the remote home's expansion.
    return '"$HOME"/' + shlex.quote(path[2:]) if path.startswith("~/") else shlex.quote(path)
