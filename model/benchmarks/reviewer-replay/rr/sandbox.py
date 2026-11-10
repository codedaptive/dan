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
  3. writes: deny every write, then allow the device files a shell writes to (/dev/null, /dev/fd/N, /dev/tty, ...).
     Layers 6-8 grant writes again in the run folders, the per-user T and C folders and the pty devices. /dev/tty
     is the calling process's controlling terminal: probe() starts its child in a new session with stdin from
     /dev/null, so a setup probe has none;
  4. reads: deny the whole home folder, /private/tmp (other run roots and results folders, other sessions' files
     and Claude Code's shared /private/tmp/claude-<uid>) and the extra trees the caller adds (the answers and cases
     folders when they are elsewhere);
  5. reads allowed again: under the home folder only what a run needs (HOME_READ_ALLOW: the rustup toolchains, the
     rustup proxies in ~/.cargo/bin, the claude binaries), the codeteam files the clone's make reads (MAKEFILES=
     zone.mk runs bin/zone-tool; zone.mk falls back to bin/swift-test-xcode; zone-tool's `docs` reads zone/docs),
     plus listing of share/ for zone-tool's codeteam_hang import, and metadata (stat, not listing or content) of
     the other folders above them and of /private/tmp, so a path lookup, a shell's `cd` or Path.resolve() can walk
     to them and to the run folders;
  6. this run's root and its temp folder, read and write (parameters, so the profile text is the same for every run
     and can be fingerprinted). The build state a run writes (HOME, CARGO_HOME, TMPDIR) is inside these two folders;
     the results folder is written by the parent only (rr/results.py);
  7. writes allowed again: the T (temp) and C (cache) folders of the per-user folder (per_user_dir: the parent of
     `getconf DARWIN_USER_TEMP_DIR`, /private/var/folders/<..>, symlinks resolved). Swift's build service and xcrun
     (behind /usr/bin/swift and /usr/bin/make) write there, whatever TMPDIR says, and every swift build in a run
     fails without it. They write only there: `xcrun --show-sdk-path` and `swift --version` work with only T and C
     writable, so the per-user folder itself and its other folders (0/ among them) stay read-only (K-23). Reads
     were already allowed by layer 1 (no layer-4 tree covers it). This rule holds the one path in the profile
     template that depends on the user (the rest are fixed paths or the RUN_ROOT/RUN_TMP parameters), so the
     template is the same for every run of one user on one machine with the same answers and cases folders.
     build_profile refuses a per-user folder that overlaps a layer-4 tree (ProfileOverlap), so the answers, the
     cases and the home folder never become writable through it;
  8. the pseudo-terminal devices, read, write and ioctl (PTY_RULE): /dev/ptmx and every /dev/ttysNNN. The
     product's test watcher runs tests under a pseudo-terminal. Devices, no storage;
  9. the terminals that existed at setup, read and write denied again (K-22): one literal per /dev/ttysNNN the
     setup lists (existing_ttys), so the run cannot read or type into another session's terminal through layer 8.
     The template (ttys=None) holds the stand-in TTY_STANDIN instead; it is the text the fingerprint hashes, so the
     fingerprint does not depend on which terminals happen to be open. Limits: a terminal opened after setup is
     not denied; and a terminal listed at setup that closes before or during the run frees its number, the kernel
     gives the lowest free number to the next openpty, so the run's own pty can land on a denied number, and
     openpty then fails with EPERM.
  Nothing else is writable.

What it does not cover is in README.md "Run boundary".
"""
from __future__ import annotations

import functools
import os
import re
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

# Read allowed again (layer 5): the paths the clone's make needs from codeteam.
CODETEAM_FILES: tuple[Path, ...] = (
    CODETEAM_HOME / "zone" / "zone.mk",
    CODETEAM_HOME / "bin" / "zone-tool",
    CODETEAM_HOME / "bin" / "swift-test-xcode",
    # file-read* on the folder literal lets Python list share/'s names to find zone-tool's codeteam_hang import,
    # not read its other files.
    CODETEAM_HOME / "share",
    CODETEAM_HOME / "share" / "codeteam_hang.py",
)
CODETEAM_TREES: tuple[Path, ...] = (CODETEAM_HOME / "zone" / "docs",)

# Write allowed again (layer 3): device files, no storage. /dev/null and /dev/zero (redirects), /dev/tty (the
# process's own controlling terminal; a setup probe has none, see probe()), and
# /dev/stdout, /dev/stderr and /dev/fd/N (a script that writes to its own output by name), /dev/dtracehelper (dyld
# registers a program's DTrace probes through it).
DEVICE_WRITE_FILES: tuple[str, ...] = ("/dev/null", "/dev/zero", "/dev/tty", "/dev/stdout", "/dev/stderr",
                                       "/dev/dtracehelper")
DEVICE_WRITE_TREES: tuple[str, ...] = ("/dev/fd",)

# sandbox-exec parameters the profile reads with (param "..."): set per run by sandbox_argv. The only places the run
# can write besides device files and the per-user T and C folders (layer 7), and the only unix sockets it can connect
# to besides mDNSResponder.
PARAMS = ("RUN_ROOT", "RUN_TMP")

GETCONF = "/usr/bin/getconf"
# Where macOS puts every user's per-user folder (/var/folders is a symlink to /private/var/folders). per_user_dir
# refuses an answer outside it: a getconf that printed nothing would otherwise give "..", which realpath resolves
# against the current folder, and the profile would grant writes there.
PER_USER_BASE = "/private/var/folders/"


# Layer 8. The product's test watcher (scripts/moot-test-idle-watch.py) runs tests under a pseudo-terminal: openpty
# opens /dev/ptmx and then the new /dev/ttysNNN, both read-write, and sets them up by ioctl. Layer 3 denies the
# writes. Reads and ioctl were already allowed by layer 1 (no layer-4 tree covers /dev); the rule names them too so
# the one line states the whole grant the pty needs. The regex takes every /dev/ttysNNN, not only the run's own:
# SBPL cannot name a device that does not exist yet. Layer 9, after it, denies again the ttys that existed at setup.
PTY_RULE = '(allow file-read* file-write* file-ioctl (literal "/dev/ptmx") (regex #"^/dev/ttys[0-9]+$"))\n'

# Layer 9. A terminal device name the profile may deny. Checked with fullmatch: `$` alone also matches before a
# trailing newline, which would let a name carry a line break into the profile text.
TTY_RE = re.compile(r"^/dev/ttys[0-9]+$")
# The stand-in literal of the profile template (build_profile(ttys=None)): valid SBPL that denies nothing real. The
# fingerprint hashes the template, as it hashes the swift shim's template with its @REAL@ stand-in, so it does not
# depend on which terminals were open at setup.
TTY_STANDIN = "@TTYS@"


class ProfileOverlap(ValueError):
    """The per-user write grant (layer 7) would contain, equal or sit inside a read-denied tree (layer 4)."""


@functools.lru_cache(maxsize=None)
def per_user_dir() -> str:
    """The per-user folder whose T and C folders layer 7 grants writes in: the parent of `getconf
    DARWIN_USER_TEMP_DIR` (which is its T folder), symlinks resolved. Taken from getconf rather than TMPDIR because
    Swift's build service and xcrun write there whatever TMPDIR says. Asked at the first call, not at import, so
    importing this module runs nothing; cached because it is fixed for the user. RuntimeError when getconf fails,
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


# The entry names existing_ttys takes: a pseudo-terminal's secondary side, ttys followed by digits only.
_TTY_NAME_RE = re.compile(r"ttys[0-9]+")


def existing_ttys(dev: str = "/dev") -> list[str]:
    """The pseudo-terminal devices in `dev` now, as full paths, sorted: every entry named ttys followed by digits
    (not ttysX, ttys1a, tty0 or ptmx). Layer 9 denies these; run.py lists them at setup."""
    return sorted(os.path.join(dev, n) for n in os.listdir(dev) if _TTY_NAME_RE.fullmatch(n))


def _tty_block(ttys) -> list[str]:
    """Layer 9's lines: the comment line, then a deny of read and write naming each tty. ttys=None gives the
    template's one stand-in literal. An empty list gives the comment line alone: a deny with no filter would deny
    every read and write. ValueError for a name that is not a /dev/ttysNNN."""
    names = [TTY_STANDIN] if ttys is None else list(ttys)
    if ttys is not None:
        for t in names:
            if not isinstance(t, str) or not TTY_RE.fullmatch(t):
                raise ValueError(f"not a terminal device name: {t!r}")
    out = [";; 9. the terminals that existed at setup (another session's), no read or write"]
    if names:
        out += ["(deny file-read* file-write*", *(f"  (literal {_q(t)})" for t in names), ")"]
    return out


def build_profile(home: Path = HOME, allowed_port: int = MINILLM_PORT, extra_deny=(), user_dir=None,
                  ttys=None) -> str:
    """The SBPL profile text. `home` is the folder whose reads are an allowlist (production: /Users/bob; the tests
    pass a stand-in). `allowed_port` is the one outbound TCP port (production: the MiniLLM port). `extra_deny` adds
    trees to layer 4 (run.py passes the answers and cases folders when no denied tree covers them). `user_dir` is
    the folder whose T and C folders layer 7 grants writes in (None: per_user_dir(); the tests pass a stand-in
    beside a stand-in home). `ttys` are the terminal devices layer 9 denies (run.py passes existing_ttys() at
    setup); None gives the template, with the stand-in TTY_STANDIN, which is the text the fingerprint hashes.
    The text holds no per-run path: RUN_ROOT and RUN_TMP come in as parameters. The per-user folder is fixed for
    the user, so the template is the same for every run with the same answers and cases folders; only the layer-9
    list differs between runs.

    ProfileOverlap when the real path of `user_dir` and of any layer-4 tree are equal or one lies inside the other:
    layer 7 comes after layers 3 and 4, so inside any layer-4 tree it overlaps it would win over layer 3's write deny
    and make part of the answers, the cases or the home folder writable, letting the run plant or replace files the
    profile is meant to keep from it. The check takes the whole per-user folder, not only T and C, so it holds
    whichever of its folders the grant names. ValueError for a tty name that is not a /dev/ttysNNN."""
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
    tty_lines = _tty_block(ttys)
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
        ";; 3. no writes but device files; layers 6-8 grant the run folders, the per-user T and C folders and the",
        ";;    pty devices again",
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
        ";; 7. the per-user T and C folders, writes (Swift's build service and xcrun); 8. the pty devices",
        f"(allow file-write* (subpath {_q(user_dir + '/T')}) (subpath {_q(user_dir + '/C')}))",
        PTY_RULE.rstrip("\n"),
        # 9. last, so it wins over layer 8 for exactly the listed devices (SBPL: the last matching rule wins).
        *tty_lines,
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
    toolchain's --version). The child starts in a new session with stdin from /dev/null, so it has no controlling
    terminal: layer 3 grants /dev/tty, which would otherwise reach the terminal the setup runs in, past layer 9."""
    return subprocess.run(sandbox_argv(profile, run_root, run_tmp, argv), capture_output=True,
                          text=True, env=env, cwd=cwd, timeout=timeout, start_new_session=True,
                          stdin=subprocess.DEVNULL)
