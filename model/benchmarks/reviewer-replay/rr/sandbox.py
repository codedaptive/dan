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
     and can be fingerprinted). The build state a run writes (HOME, CARGO_HOME, TMPDIR) is inside these two folders;
     the results folder is written by the parent only (rr/results.py);
  7. writes allowed again: the per-user folder (per_user_dir: the parent of `getconf DARWIN_USER_TEMP_DIR`,
     /private/var/folders/<..>, symlinks resolved). Swift's build service and xcrun (behind /usr/bin/swift and
     /usr/bin/make) write their T (temp) and C (cache) folders there, whatever TMPDIR says, and every swift build
     in a run fails without it. Its reads were already allowed by layer 1 (no layer-4 tree covers it). This rule
     holds the one path in the profile text that depends on the user (the rest are fixed paths or the
     RUN_ROOT/RUN_TMP parameters), so the profile is the same for every run of one user on one machine with the
     same answers and cases folders.
     build_profile refuses a per-user folder that overlaps a layer-4 tree (ProfileOverlap), so the answers, the
     cases and the home folder never become writable through it;
  8. the pseudo-terminal devices, read, write and ioctl (PTY_RULE): /dev/ptmx and every /dev/ttysNNN. The
     product's test watcher runs tests under a pseudo-terminal. Devices, no storage. Nothing else is writable.

What it does not cover is in README.md "Run boundary".
"""
from __future__ import annotations

import functools
import os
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
# can write besides device files and the per-user folder (layer 7), and the only unix sockets it can connect to
# besides mDNSResponder.
PARAMS = ("RUN_ROOT", "RUN_TMP")

GETCONF = "/usr/bin/getconf"
# Where macOS puts every user's per-user folder (/var/folders is a symlink to /private/var/folders). per_user_dir
# refuses an answer outside it: a getconf that printed nothing would otherwise give "..", which realpath resolves
# against the current folder, and the profile would grant writes there.
PER_USER_BASE = "/private/var/folders/"


# Layer 8. The product's test watcher (scripts/moot-test-idle-watch.py) runs tests under a pseudo-terminal: openpty
# opens /dev/ptmx and then the new /dev/ttysNNN, both read-write, and sets them up by ioctl. Layer 3 denies the
# writes. Reads and ioctl were already allowed by layer 1 (no layer-4 tree covers /dev); the rule names them anyway
# because it is byte for byte the line round 1's profile ends with (Designer-Model's live run.py), and the profile
# is a fingerprinted text. The regex takes every /dev/ttysNNN, not only the run's own: SBPL cannot name a device
# that does not exist yet (README.md "Run boundary", "Not covered").
PTY_RULE = '(allow file-read* file-write* file-ioctl (literal "/dev/ptmx") (regex #"^/dev/ttys[0-9]+$"))\n'


class ProfileOverlap(ValueError):
    """The per-user write grant (layer 7) would contain, equal or sit inside a read-denied tree (layer 4)."""


@functools.lru_cache(maxsize=None)
def per_user_dir() -> str:
    """The per-user folder layer 7 grants writes in: the parent of `getconf DARWIN_USER_TEMP_DIR` (which holds T, C
    and the rest), symlinks resolved. Asked at the first call, not at import, so importing this module runs nothing;
    cached because it is fixed for the user. The computation is round 1's (Designer-Model's run.py), kept
    exactly so the profile text, and with it the fingerprint, matches round 1's. RuntimeError when getconf fails,
    prints nothing or a relative path, or the result is not under PER_USER_BASE."""
    res = subprocess.run([GETCONF, "DARWIN_USER_TEMP_DIR"], capture_output=True, text=True, timeout=10)
    out = res.stdout.strip()
    if res.returncode != 0 or not out or not out.startswith("/"):
        raise RuntimeError(f"getconf DARWIN_USER_TEMP_DIR: exit {res.returncode}, output {res.stdout!r} "
                           f"{res.stderr.strip()!r}")
    d = os.path.realpath(os.path.join(out, ".."))
    if not d.startswith(PER_USER_BASE):
        raise RuntimeError(f"per-user folder {d} (from getconf {out!r}) is not under {PER_USER_BASE}")
    return d


def _overlaps(a: str, b: str) -> bool:
    """Whether two real paths are equal or one lies inside the other."""
    pa, pb = Path(a), Path(b)
    return _under(pa, pb) or _under(pb, pa)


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


def build_profile(home: Path = HOME, allowed_port: int = MINILLM_PORT, extra_deny=(), user_dir=None) -> str:
    """The SBPL profile text. `home` is the folder whose reads are an allowlist (production: /Users/bob; the tests
    pass a stand-in). `allowed_port` is the one outbound TCP port (production: the MiniLLM port). `extra_deny` adds
    trees to layer 4 (run.py passes the answers and cases folders when no denied tree covers them). `user_dir` is
    the folder layer 7 grants writes in (None: per_user_dir(); the tests pass a stand-in beside a stand-in home).
    The text holds no per-run path: RUN_ROOT and RUN_TMP come in as parameters. The one path that depends on the
    user, the per-user folder, is fixed for that user.

    ProfileOverlap when the real path of `user_dir` and of any layer-4 tree are equal or one lies inside the other:
    layer 7 comes after layers 3 and 4, so inside any layer-4 tree it overlaps it would win over layer 3's write deny
    and make the answers, the cases or the home folder writable (all of a tree it covers, or the part of one it lies
    inside), letting the run plant or replace files the profile is meant to keep from it."""
    home = Path(home)
    port = int(allowed_port)
    if not 0 < port < 65536:
        raise ValueError(f"not a TCP port: {allowed_port!r}")
    deny = denied_roots(home, extra_deny)
    user_dir = per_user_dir() if user_dir is None else str(user_dir)
    if not user_dir.startswith("/"):
        raise ValueError(f"per-user folder must be an absolute path: {user_dir!r}")
    user_real = os.path.realpath(user_dir)
    for t in deny:
        if _overlaps(user_real, os.path.realpath(t)):
            raise ProfileOverlap(f"per-user write grant {user_dir} overlaps the read-denied tree {t}")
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
        # Layers 7 (the per-user folder) and 8 (the pseudo-terminal devices) are also writable. This emitted line
        # is kept as round 1 wrote it, because editing it changes every fingerprint.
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
    # 7. the per-user folder, writes, and 8. the pseudo-terminal devices. Appended after the joined text, with a
    # blank line and no comment line before them, because that is the exact text round 1's profile ends with
    # (Designer-Model's run.py appends f'\n(allow file-write* (subpath "{USER_VAR_DIR}"))\n' and then the pty
    # rule); the profile is a fingerprinted harness text, so any other spelling would stop this harness's
    # fingerprints matching round 1's for the same setup.
    return "\n".join(lines) + "\n" + f"\n(allow file-write* (subpath {_q(user_dir)}))\n" + PTY_RULE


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
