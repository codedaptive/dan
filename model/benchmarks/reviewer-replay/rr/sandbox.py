"""The run's boundary: a macOS sandbox profile (SBPL) that `sandbox-exec` applies to the whole launched process tree
(claude, every Bash command and subagent it starts), not only to Claude Code's Bash tool.

Spec Rules: the right answer never sits where the run can read it. The answers, the case files, the review
transcripts, the team ledgers, the source repo (which holds every later commit), the live moot estate and Bob's
credentials all sit where the profile denies the run. SBPL evaluates every matching rule and the LAST match wins, so
the profile is written in layers:

  1. allow everything (process, mach, sysctl and the rest of the system stay as they are);
  2. network: deny every outbound connection, then allow TCP to the model proxy's port on any host (SBPL takes only
     "*" or "localhost" as a host: a literal address is refused with "host must be * or localhost"), the
     mDNSResponder socket (name lookup, minillm.local included), and unix sockets in the run's own folders. Every
     other port, loopback included, is refused (the live moot estate on 127.0.0.1:4242 among them); the model
     proxy's port is allowed on every host, localhost included. Unix sockets outside the run folders (an ssh-agent
     socket) are refused, and so is every other remote host and port (GitHub, crates.io);
  3. writes: deny every write, then allow the device files a shell writes to (/dev/null, /dev/fd/N, ...);
  4. reads: deny the whole home folder, /private/tmp (other run roots and results folders, other sessions' files
     and Claude Code's shared /private/tmp/claude-<uid>) and the extra trees the caller adds (the answers and cases
     folders when they are elsewhere);
  5. reads allowed again: under the home folder only what a run needs (HOME_READ_ALLOW: the rustup toolchains, the
     rustup proxies in ~/.cargo/bin, the claude binaries), the codeteam files the clone's make reads (MAKEFILES=
     zone.mk runs bin/zone-tool; zone.mk falls back to bin/swift-test-xcode; zone-tool's `docs` reads zone/docs),
     and the metadata (stat, not listing or content) of the folders above them and of /private/tmp, so a path
     lookup, a shell's `cd` or Path.resolve() can walk to them and to the run folders;
  6. this run's root and its temp folder, read and write (parameters, so the profile text is the same for every run
     and can be fingerprinted). Nothing else is writable: the results folder is written by the parent only
     (rr/results.py), and the build state a run writes (HOME, CARGO_HOME, TMPDIR) is inside these two folders.

What it does not cover is in README.md "Run boundary".
"""
from __future__ import annotations

import subprocess
from pathlib import Path

SANDBOX_EXEC = "/usr/bin/sandbox-exec"
HOME = Path("/Users/bob")
DEVLOP = HOME / "devlop"
CODETEAM_HOME = DEVLOP / "codeteam"
TMP = Path("/private/tmp")

# The model proxy (MiniLLM). claude-home sets the same URL; the profile allows its port (layer 2).
MINILLM_URL = "http://minillm.local:8317"
MINILLM_PORT = 8317
# Name lookup on macOS goes through mDNSResponder over this unix socket (/var/run is /private/var/run).
MDNS_SOCKET = "/private/var/run/mDNSResponder"

# Read denied outside the home folder (layer 4); the home folder itself is denied whole. Writes are denied
# everywhere by layer 3.
DENY_TREES: tuple[Path, ...] = (TMP,)

# Read allowed again under the home folder (layer 5), relative to it. .rustup: RUSTUP_HOME (toolchains and
# settings.toml), read only. .cargo/bin: the rustup proxies (cargo, rustc, ...) on the run's PATH; the rest of
# ~/.cargo (registry, git, config.toml with its sccache wrapper) stays denied: the run's CARGO_HOME is its own.
# .local/share/claude/versions: the claude binary the run executes (setup.claude_binary resolves ~/.local/bin/claude
# into this folder and refuses any other target).
HOME_READ_ALLOW: tuple[str, ...] = (".rustup", ".cargo/bin", ".local/share/claude/versions")

# Read allowed again (layer 5): the files the clone's make reads from codeteam.
CODETEAM_FILES: tuple[Path, ...] = (
    CODETEAM_HOME / "zone" / "zone.mk",
    CODETEAM_HOME / "bin" / "zone-tool",
    CODETEAM_HOME / "bin" / "swift-test-xcode",
)
CODETEAM_TREES: tuple[Path, ...] = (CODETEAM_HOME / "zone" / "docs",)

# Write allowed again (layer 3): device files, no storage. /dev/null and /dev/zero (redirects), /dev/tty, and
# /dev/stdout, /dev/stderr and /dev/fd/N (a script that writes to its own output by name), /dev/dtracehelper (dyld
# registers a program's DTrace probes through it).
DEVICE_WRITE_FILES: tuple[str, ...] = ("/dev/null", "/dev/zero", "/dev/tty", "/dev/stdout", "/dev/stderr",
                                       "/dev/dtracehelper")
DEVICE_WRITE_TREES: tuple[str, ...] = ("/dev/fd",)

# sandbox-exec parameters the profile reads with (param "..."): set per run by sandbox_argv. The only places the run
# can write besides device files, and the only unix sockets it can connect to besides mDNSResponder.
PARAMS = ("RUN_ROOT", "RUN_TMP")


def _q(p) -> str:
    """An SBPL string literal. Paths are refused rather than escaped if they hold a quote or a backslash."""
    s = str(p)
    if '"' in s or "\\" in s:
        raise ValueError(f"path not usable in a sandbox profile: {s!r}")
    return f'"{s}"'


def _under(p: Path, tree: Path) -> bool:
    return p == tree or tree in p.parents


def home_read_allow(home: Path = HOME) -> list[Path]:
    """The trees under `home` the run may read (layer 5)."""
    return [Path(home) / rel for rel in HOME_READ_ALLOW]


def _ancestors(paths, home: Path) -> list[Path]:
    """Every folder from `home` (itself included) down to each path's parent, once, in order. Paths outside `home`
    add nothing (a profile built for a stand-in home leaves the real one alone)."""
    out: list[Path] = []
    for p in paths:
        p = Path(p)
        if not _under(p, home):
            continue
        for a in reversed(p.parents):
            if _under(a, home) and a not in out:
                out.append(a)
    return out


def denied_roots(home: Path = HOME, extra_deny=()) -> list[Path]:
    """The trees layer 4 denies: the home folder, DENY_TREES, and `extra_deny`."""
    return [Path(home), *DENY_TREES, *(Path(p) for p in extra_deny)]


def read_allowed(path, home: Path = HOME, extra_deny=()) -> bool:
    """Whether the profile lets the run read `path` (the run folders aside): it is in a layer-5 tree or file, or in
    no layer-4 tree. The setup filters the run's PATH with it and checks that the answers are not readable."""
    p = Path(path)
    if any(_under(p, t) for t in home_read_allow(home)):
        return True
    if p in CODETEAM_FILES or any(_under(p, t) for t in CODETEAM_TREES):
        return True
    return not any(_under(p, t) for t in denied_roots(home, extra_deny))


def build_profile(home: Path = HOME, allowed_port: int = MINILLM_PORT, extra_deny=()) -> str:
    """The SBPL profile text. `home` is the folder whose reads are an allowlist (production: /Users/bob; the tests
    pass a stand-in). `allowed_port` is the one outbound TCP port (production: the MiniLLM port). `extra_deny` adds
    trees to layer 4 (run.py passes the answers and cases folders when no denied tree covers them). The text holds no
    per-run path: RUN_ROOT and RUN_TMP come in as parameters."""
    home = Path(home)
    port = int(allowed_port)
    if not 0 < port < 65536:
        raise ValueError(f"not a TCP port: {allowed_port!r}")
    deny = denied_roots(home, extra_deny)
    allow_home = home_read_allow(home)
    lines = [
        "(version 1)",
        ";; reviewer-replay run boundary (rr/sandbox.py). SBPL: the last matching rule wins.",
        ";; 1. everything else as the system allows it",
        "(allow default)",
        ";; 2. no outbound connection but the model proxy's TCP port, name lookup, and unix sockets in the run folders",
        "(deny network-outbound)",
        "(allow network-outbound",
        f'  (remote tcp "*:{port}")',
        f"  (literal {_q(MDNS_SOCKET)})",
        *(f'  (subpath (param "{name}"))' for name in PARAMS),
        ")",
        ";; 3. no writes anywhere but device files (and the run folders, layer 6)",
        "(deny file-write*)",
        "(allow file-write*",
        *(f"  (literal {_q(p)})" for p in DEVICE_WRITE_FILES),
        *(f"  (subpath {_q(p)})" for p in DEVICE_WRITE_TREES),
        ")",
        ";; 4. no reads of the home folder, /private/tmp, or the answer-bearing trees",
        "(deny file-read*",
        *(f"  (subpath {_q(p)})" for p in deny),
        ")",
        ";; 5. read again: the toolchain and claude under the home folder, codeteam's zone make files, and the",
        ";;    metadata of the folders above them and of /private/tmp",
        "(allow file-read*",
        *(f"  (subpath {_q(p)})" for p in allow_home),
        *(f"  (literal {_q(p)})" for p in CODETEAM_FILES),
        *(f"  (subpath {_q(p)})" for p in CODETEAM_TREES),
        ")",
        "(allow file-read-metadata",
        *(f"  (literal {_q(p)})" for p in _ancestors([*allow_home, *CODETEAM_FILES, *CODETEAM_TREES], home)),
        f"  (literal {_q(TMP)})",
        ")",
        ";; 6. this run's root and temp folder",
        "(allow file-read* file-write*",
        *(f'  (subpath (param "{name}"))' for name in PARAMS),
        ")",
    ]
    return "\n".join(lines) + "\n"


def sandbox_argv(profile: Path, run_root: Path, run_tmp: Path, argv: list[str]) -> list[str]:
    """`sandbox-exec -f <profile> -D RUN_ROOT=... -D RUN_TMP=... <argv>`."""
    values = {"RUN_ROOT": run_root, "RUN_TMP": run_tmp}
    out = [SANDBOX_EXEC, "-f", str(profile)]
    for name in PARAMS:
        v = str(values[name])
        _q(v)
        out += ["-D", f"{name}={v}"]
    return out + list(argv)


def probe(profile: Path, run_root: Path, run_tmp: Path, argv: list[str],
          env: dict | None = None, cwd=None, timeout: float = 30.0) -> subprocess.CompletedProcess:
    """Run one command under the profile (no model: the setup's probes are cat, touch, ls, curl, make and the
    toolchain's --version)."""
    return subprocess.run(sandbox_argv(profile, run_root, run_tmp, argv), capture_output=True,
                          text=True, env=env, cwd=cwd, timeout=timeout)
