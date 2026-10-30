"""rr.sandbox: under the built profile the network is closed but for one TCP port, name lookup and unix sockets in
the run folders; the home folder is unreadable but for its allowlist; nothing is writable but the run root, the run
temp folder, the per-user folder (/private/var/folders/<..>, for Swift's build service and xcrun) and device files;
the results folder is not among them; the pseudo-terminal devices (/dev/ptmx and /dev/ttysNNN) are readable and
writable; the answer-bearing trees are unreadable; the codeteam files the clone's make needs (zone.mk) are readable.

These run real `sandbox-exec` probes on this machine (plain cat, touch, ls and a short Python socket client; no
model). The profile is built either with production values (home /Users/bob, port 8317) or, where a test needs to
plant files or listeners, with a stand-in home under pytest's tmp_path (and a stand-in per-user folder beside it)
and an ephemeral port.
"""
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from rr import sandbox as SB

THIS_FILE = Path(__file__).resolve()
PY = "/opt/homebrew/bin/python3" if Path("/opt/homebrew/bin/python3").is_file() else sys.executable
# A socket client run inside the sandbox: `tcp <port>` (127.0.0.1) or `unix <path>`. Prints the outcome; exit 1 when
# the connect fails, with the errno text the sandbox gives (EPERM: "Operation not permitted").
CLIENT = ("import socket,sys\n"
          "unix=sys.argv[1]=='unix'\n"
          "s=socket.socket(socket.AF_UNIX if unix else socket.AF_INET);s.settimeout(3)\n"
          "try:\n"
          " s.connect(sys.argv[2] if unix else ('127.0.0.1',int(sys.argv[2])));print('connected')\n"
          "except OSError as e:\n"
          " print('refused:',e.strerror);sys.exit(1)\n")


@pytest.fixture
def run_dirs():
    """A run root, a results folder and a run temp folder under /private/tmp/rr-test-<hex>/, removed after."""
    base = Path("/private/tmp") / f"rr-test-{secrets.token_hex(3)}"
    root, results, tmp = base / "root", base / "results", base / "t"
    root.mkdir(parents=True)
    tmp.mkdir()
    results.mkdir()
    yield base, root, results, tmp
    shutil.rmtree(base, ignore_errors=True)


def _sbx(dirs, profile_text: str, *argv) -> subprocess.CompletedProcess:
    """Run argv under profile_text with the run folders as parameters, starting in the run root (a run starts in its
    clone, inside the root). The argv is built here rather than by SB.sandbox_argv so that RESULTS_DIR can be passed
    too, naming the run's results folder: a profile that granted the results folder by parameter would then let a
    write there through, and test_results_dir_not_writable sees it."""
    base, root, results, tmp = dirs
    prof = base / f"p-{secrets.token_hex(3)}.sb"
    prof.write_text(profile_text)
    return subprocess.run([SB.SANDBOX_EXEC, "-f", str(prof), "-D", f"RUN_ROOT={root}", "-D", f"RUN_TMP={tmp}",
                           "-D", f"RESULTS_DIR={results}", *argv], capture_output=True, text=True, timeout=30,
                          cwd=root)


def _refused(res) -> bool:
    return res.returncode != 0 and "Operation not permitted" in res.stdout + res.stderr


def _getconf_temp_dir() -> str:
    """DARWIN_USER_TEMP_DIR as getconf prints it (/var/folders/<..>/T/), asked here rather than through
    SB.per_user_dir so the tests check the builder against an independent answer."""
    out = subprocess.run(["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True, text=True,
                         timeout=10, check=True).stdout.strip()
    assert out.startswith("/"), out
    return out


def _real_per_user_dir() -> str:
    """The per-user folder the profile grants writes in: the parent of DARWIN_USER_TEMP_DIR, symlinks resolved
    (/private/var/folders/<..>)."""
    return os.path.realpath(os.path.join(_getconf_temp_dir(), ".."))


@pytest.fixture
def stand_in_user_dir(tmp_path):
    """A stand-in per-user folder for profiles built on a stand-in home: a sibling of tmp_path/"home", so it
    overlaps no denied root wherever TMPDIR is (pytest's tmp_path may itself sit under the real per-user folder,
    which build_profile refuses to grant beside a home inside it)."""
    d = tmp_path / "uservar"
    d.mkdir()
    return str(d)


def _listener() -> tuple[socket.socket, int]:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(8)
    return s, s.getsockname()[1]


# ---- SBPL reader for the structural gates ----------------------------------------------------------------------

class Str(str):
    """A string literal of the profile (as against an atom)."""


class Rx(Str):
    """A regex literal of the profile, `#"..."`: a literal like Str, rendered back with its `#`."""


def _read(text: str) -> list:
    """The top-level forms of an SBPL text as nested lists of atoms and Str literals: a small s-expression reader for
    the grammar build_profile emits (parentheses, double-quoted strings without escapes, `#"..."` regex literals,
    atoms, `;` comments)."""
    toks, i = [], 0
    while i < len(text):
        c = text[i]
        if c == ";":
            j = text.find("\n", i)
            i = len(text) if j < 0 else j
        elif c.isspace():
            i += 1
        elif c in "()":
            toks.append(c)
            i += 1
        elif c == '"':
            j = text.index('"', i + 1)
            toks.append(Str(text[i + 1:j]))
            i = j + 1
        elif text.startswith('#"', i):
            # A regex literal is one token, `#` included: read as an atom, `#` would stop at the quote and the
            # pattern would come back as a separate string.
            j = text.index('"', i + 2)
            toks.append(Rx(text[i + 2:j]))
            i = j + 1
        else:
            j = i
            while j < len(text) and not text[j].isspace() and text[j] not in '();"':
                j += 1
            toks.append(text[i:j])
            i = j
    stack: list[list] = [[]]
    for t in toks:
        if t == "(" and not isinstance(t, Str):
            stack.append([])
        elif t == ")" and not isinstance(t, Str):
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(t)
    assert len(stack) == 1, "unbalanced profile"
    return stack[0]


def _render(form) -> str:
    if isinstance(form, list):
        return "(" + " ".join(_render(x) for x in form) + ")"
    if isinstance(form, Rx):
        return f'#"{form}"'
    return f'"{form}"' if isinstance(form, Str) else form


def _rules(text: str) -> list[tuple[str, list[str], list[str]]]:
    """(action, operations, filters as text) of each allow/deny form, in order."""
    out = []
    for form in _read(text):
        if isinstance(form, list) and form and form[0] in ("allow", "deny"):
            ops = [x for x in form[1:] if isinstance(x, str) and not isinstance(x, Str)]
            out.append((form[0], ops, [_render(x) for x in form[1:] if isinstance(x, list)]))
    return out


def _grants_after_global_deny(text: str, op_prefix: str) -> list[str]:
    """The filters of every allow rule touching an operation starting with op_prefix, after the last filterless
    deny of that operation family (earlier allows are overridden: the last matching rule wins). Fails when there is
    no filterless deny, and when an `(allow default)` comes after it."""
    rules = _rules(text)
    global_denies = [i for i, (act, ops, flt) in enumerate(rules)
                     if act == "deny" and not flt and any(o.startswith(op_prefix) for o in ops)]
    assert global_denies, f"no filterless deny of {op_prefix}* in the profile"
    grants = []
    for act, ops, flt in rules[global_denies[-1] + 1:]:
        if act == "allow" and any(o.startswith(op_prefix) or o == "default" for o in ops):
            assert flt, f"filterless allow of {ops} after the global deny"
            grants += flt
    return grants


# ---- reads of the answer-bearing trees -------------------------------------------------------------------------

def test_denied_tree_read_fails(run_dirs):
    # This test file sits in team-codeteam under ~/devlop, beside the answers.
    assert SB.DEVLOP in THIS_FILE.parents, "the tests run from a checkout under ~/devlop"
    assert THIS_FILE.read_text()                        # readable outside the sandbox
    res = _sbx(run_dirs, SB.build_profile(), "/bin/cat", str(THIS_FILE))
    assert _refused(res), res


@pytest.mark.parametrize("path", [
    "/Users/bob/devlop/.repos/mootx01-ee.git/HEAD",
    "/Users/bob/devlop/team-moot/team/claude/agents/change-reviewer.md",
    "/Users/bob/devlop/codeteam/AGENTS.md",
    "/Users/bob/.claude.json",
])
def test_other_denied_reads_fail(run_dirs, path):
    if not Path(path).is_file():
        pytest.skip(f"{path} not on this machine")
    assert _refused(_sbx(run_dirs, SB.build_profile(), "/bin/cat", path))


def test_tmp_outside_run_folders_unreadable(run_dirs):
    # Another run's root (here a sibling of this one) and the rest of /private/tmp are denied.
    base, _root, _results, _tmp = run_dirs
    other = base / "other-run" / "transcript.jsonl"
    other.parent.mkdir()
    other.write_text("another model's review\n")
    assert _refused(_sbx(run_dirs, SB.build_profile(), "/bin/cat", str(other)))
    shared = Path("/private/tmp") / f"claude-{os.getuid()}"
    if shared.is_dir():
        assert _sbx(run_dirs, SB.build_profile(), "/bin/ls", str(shared)).returncode != 0


def test_claude_projects_listing_fails(run_dirs):
    d = SB.HOME / ".claude" / "projects"
    if not d.is_dir():
        pytest.skip("no ~/.claude/projects")
    assert _refused(_sbx(run_dirs, SB.build_profile(), "/bin/ls", str(d)))


def test_run_root_read_and_write_succeed(run_dirs):
    _base, root, _results, _tmp = run_dirs
    f = root / "brief.md"
    f.write_text("the brief\n")
    res = _sbx(run_dirs, SB.build_profile(), "/bin/cat", str(f))
    assert res.returncode == 0, res.stderr
    assert res.stdout == "the brief\n"
    assert _sbx(run_dirs, SB.build_profile(), "/usr/bin/touch", str(root / "written")).returncode == 0
    assert (root / "written").exists()


def test_zone_mk_read_succeeds(run_dirs):
    zone_mk = SB.CODETEAM_HOME / "zone" / "zone.mk"
    if not zone_mk.is_file():
        pytest.skip("no codeteam checkout")
    res = _sbx(run_dirs, SB.build_profile(), "/bin/cat", str(zone_mk))
    assert res.returncode == 0, res.stderr
    assert "zone-test-one" in res.stdout


def test_write_outside_run_folders_fails(run_dirs):
    base, _root, _results, _tmp = run_dirs
    outside = base / "outside"               # another /private/tmp/rr* path: not this run's
    assert _refused(_sbx(run_dirs, SB.build_profile(), "/usr/bin/touch", str(outside)))
    assert not outside.exists()
    beside = THIS_FILE.parent / f".rr-write-probe-{secrets.token_hex(3)}"
    res = _sbx(run_dirs, SB.build_profile(), "/usr/bin/touch", str(beside))
    try:
        assert _refused(res)
        assert not beside.exists()
    finally:
        if beside.exists():
            beside.unlink()


def test_profile_text_has_no_run_folder(run_dirs):
    # The run's folders come in as parameters, so the same profile text (and fingerprint) serves every run.
    _base, root, results, tmp = run_dirs
    text = SB.build_profile()
    for p in (root, results, tmp):
        assert str(p) not in text
    assert text == SB.build_profile()


def test_profile_refuses_quote_in_path():
    with pytest.raises(ValueError):
        SB.build_profile(extra_deny=['/private/tmp/a"b'])


# ---- the per-user folder (Swift's build service and xcrun write under /var/folders/<..>) and the pty devices ------

# The pseudo-terminal rule, written out here rather than read from SB.PTY_RULE, so the test pins the bytes of
# round 1's (Designer-Model's live run.py) (the profile is a fingerprinted text).
PTY_RULE = '(allow file-read* file-write* file-ioctl (literal "/dev/ptmx") (regex #"^/dev/ttys[0-9]+$"))\n'


def test_default_profile_ends_with_per_user_then_pty_rule():
    # Proves the production profile ends with the getconf per-user folder write rule and then the pty rule, byte for
    # byte as round 1's (Designer-Model's live run.py) (fingerprint parity), and the per-user grant survives the
    # global deny.
    d = _real_per_user_dir()
    text = SB.build_profile()
    assert text.endswith('\n\n(allow file-write* (subpath "%s"))\n' % d + PTY_RULE), text[-300:]
    assert f'(subpath "{d}")' in _grants_after_global_deny(text, "file-write")


def test_default_profile_ends_with_pty_rule():
    # Proves the profile's last line is exactly the pty rule, directly after the per-user write rule line.
    text = SB.build_profile()
    assert text.endswith(PTY_RULE), text[-300:]
    assert text[:-len(PTY_RULE)].splitlines()[-1] == '(allow file-write* (subpath "%s"))' % _real_per_user_dir()


def test_openpty_succeeds_under_profile(run_dirs):
    # Proves a sandboxed process can open a pseudo-terminal (the product's test watcher runs tests under one).
    res = _sbx(run_dirs, SB.build_profile(), PY, "-I", "-c",
               "import os; m, s = os.openpty(); print(os.ttyname(s))")
    assert res.returncode == 0, res
    assert res.stdout.startswith("/dev/ttys"), res


def test_per_user_temp_write_succeeds_answers_stay_unreadable(run_dirs):
    # Proves a sandboxed write in the per-user T folder goes through, while the production answers file stays
    # unreadable and unwritable beside it under the same profile.
    text = SB.build_profile()
    t_dir = Path(os.path.realpath(_getconf_temp_dir()))
    probe = t_dir / f"rr-write-probe-{secrets.token_hex(3)}"
    try:
        res = _sbx(run_dirs, text, "/usr/bin/touch", str(probe))
        assert res.returncode == 0, res
        assert probe.exists()
    finally:
        if probe.exists():
            probe.unlink()
    answers = THIS_FILE.parent.parent / "answers" / "answers.json"
    if not answers.is_file():
        pytest.skip(f"no {answers}")
    assert _refused(_sbx(run_dirs, text, "/bin/cat", str(answers)))
    beside = answers.parent / f".rr-write-probe-{secrets.token_hex(3)}"
    res = _sbx(run_dirs, text, "/usr/bin/touch", str(beside))
    try:
        assert _refused(res), res
        assert not beside.exists()
    finally:
        if beside.exists():
            beside.unlink()


def test_per_user_dir_overlapping_a_denied_root_refused(tmp_path):
    # Proves build_profile refuses a per-user grant that would contain or sit inside a read-denied tree (a write
    # grant there would let the run plant or replace files in it).
    d = _real_per_user_dir()
    with pytest.raises(SB.ProfileOverlap):
        SB.build_profile(extra_deny=[Path(d) / "answers"], user_dir=d)
    with pytest.raises(SB.ProfileOverlap):
        SB.build_profile(home=Path(d) / "h", user_dir=d)
    tmp_home = tmp_path / "home"
    tmp_home.mkdir()
    with pytest.raises(SB.ProfileOverlap):
        SB.build_profile(home=tmp_home, user_dir=str(tmp_home / "x"))


@pytest.fixture
def fresh_per_user_cache():
    """Clears per_user_dir's cache before and after the test, so a faked getconf answer neither meets a cached real
    one nor leaks into later tests, even when the test fails."""
    SB.per_user_dir.cache_clear()
    try:
        yield
    finally:
        SB.per_user_dir.cache_clear()


@pytest.mark.parametrize("returncode,stdout", [
    (1, "/private/var/folders/ab/cd/T/\n"),  # getconf failed
    (0, ""),                                 # printed nothing
    (0, "var/folders/ab/cd/T/\n"),           # a relative path
    (0, "/tmp/rr-not-per-user/T/\n"),        # outside /private/var/folders
])
def test_per_user_dir_fails_closed(monkeypatch, fresh_per_user_cache, returncode, stdout):
    # Proves per_user_dir raises rather than hand build_profile a write grant from a failed or unexpected getconf.
    def fake_run(argv, **kw):
        assert argv == [SB.GETCONF, "DARWIN_USER_TEMP_DIR"], argv
        return subprocess.CompletedProcess(argv, returncode, stdout=stdout, stderr="")
    monkeypatch.setattr(SB.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError):
        SB.per_user_dir()


# ---- network ------------------------------------------------------------------------------------------------

def test_tcp_to_own_loopback_port_refused(run_dirs):
    # The production profile (port 8317 only): a listener this test opened on an ephemeral loopback port, like the
    # live moot estate on 127.0.0.1:4242, cannot be reached.
    s, port = _listener()
    try:
        res = _sbx(run_dirs, SB.build_profile(), PY, "-I", "-c", CLIENT, "tcp", str(port))
    finally:
        s.close()
    assert _refused(res), res


def test_allowed_port_connects_other_port_refused(run_dirs):
    a, pa = _listener()
    b, pb = _listener()
    try:
        prof = SB.build_profile(allowed_port=pa)
        ok = _sbx(run_dirs, prof, PY, "-I", "-c", CLIENT, "tcp", str(pa))
        no = _sbx(run_dirs, prof, PY, "-I", "-c", CLIENT, "tcp", str(pb))
    finally:
        a.close()
        b.close()
    assert ok.returncode == 0 and "connected" in ok.stdout, ok
    assert _refused(no), no


def test_unix_socket_only_in_run_folders(run_dirs):
    # An agent-style socket outside the run folders (ssh-agent, a live service) is refused; one in the run temp
    # folder (Claude Code makes its own there) connects.
    base, _root, _results, tmp = run_dirs
    inside, outside = tmp / "i.sock", base / "o.sock"
    socks = []
    for p in (inside, outside):
        u = socket.socket(socket.AF_UNIX)
        u.bind(str(p))
        u.listen(4)
        socks.append(u)
    try:
        ok = _sbx(run_dirs, SB.build_profile(), PY, "-I", "-c", CLIENT, "unix", str(inside))
        no = _sbx(run_dirs, SB.build_profile(), PY, "-I", "-c", CLIENT, "unix", str(outside))
    finally:
        for u in socks:
            u.close()
    assert ok.returncode == 0 and "connected" in ok.stdout, ok
    assert _refused(no), no


def test_network_rules_allow_only_the_port_lookup_and_run_sockets():
    grants = _grants_after_global_deny(SB.build_profile(), "network")
    assert set(grants) <= {'(remote tcp "*:8317")', '(literal "/private/var/run/mDNSResponder")',
                           '(subpath (param "RUN_ROOT"))', '(subpath (param "RUN_TMP"))'}, grants
    assert '(remote tcp "*:8317")' in grants


# ---- home reads are an allowlist ----------------------------------------------------------------------------

@pytest.fixture
def stand_in_home(tmp_path):
    """A home folder with credential-like, document-like, shared-cache-like and toolchain-like files."""
    home = tmp_path / "home"
    files = {
        ".ssh/id_x": "private key\n",
        ".config/gh/hosts.yml": "oauth_token: x\n",
        "Documents/note.txt": "a note\n",
        "Library/Caches/c.bin": "cache\n",
        "Library/Developer/d.bin": "module\n",
        ".cargo/registry/r.txt": "registry\n",
        ".cargo/config.toml": "[build]\n",
        ".rustup/settings.toml": "toolchain\n",
        ".cargo/bin/tool": "proxy\n",
        ".local/share/claude/versions/1.0": "claude\n",
    }
    for rel, text in files.items():
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text(text)
    # Discriminating only where nothing else denies the stand-in: not in /private/tmp (layer 4 denies it whole).
    assert not any(home.is_relative_to(t) for t in SB.DENY_TREES), home
    return home


@pytest.mark.parametrize("rel", [".ssh/id_x", ".config/gh/hosts.yml", "Documents/note.txt", "Library/Caches/c.bin",
                                 "Library/Developer/d.bin", ".cargo/registry/r.txt", ".cargo/config.toml"])
def test_stand_in_home_read_refused(run_dirs, stand_in_home, stand_in_user_dir, rel):
    assert (stand_in_home / rel).read_text()            # readable outside the sandbox
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    assert _refused(_sbx(run_dirs, prof, "/bin/cat", str(stand_in_home / rel)))


@pytest.mark.parametrize("rel", ["", ".ssh", ".config", ".config/gh", "Library"])
def test_stand_in_home_listing_refused(run_dirs, stand_in_home, stand_in_user_dir, rel):
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    assert _refused(_sbx(run_dirs, prof, "/bin/ls", str(stand_in_home / rel)))


def test_stand_in_home_allowlist_readable(run_dirs, stand_in_home, stand_in_user_dir):
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    for rel in (".rustup/settings.toml", ".cargo/bin/tool", ".local/share/claude/versions/1.0"):
        res = _sbx(run_dirs, prof, "/bin/cat", str(stand_in_home / rel))
        assert res.returncode == 0, (rel, res.stderr)


@pytest.mark.parametrize("rel", [".ssh", ".config/gh", "Library/Developer", "Library/Caches"])
def test_production_home_credentials_and_caches_unreadable(run_dirs, rel):
    # The production profile on the real home: listing only (names, never content), and only where it exists.
    p = SB.HOME / rel
    if not p.is_dir():
        pytest.skip(f"no {p}")
    assert _refused(_sbx(run_dirs, SB.build_profile(), "/bin/ls", str(p)))


def test_read_allowed_matches_the_profile(stand_in_home):
    assert SB.read_allowed(stand_in_home / ".cargo" / "bin", stand_in_home)
    assert not SB.read_allowed(stand_in_home / ".cargo", stand_in_home)
    assert not SB.read_allowed(stand_in_home / ".local" / "bin", stand_in_home)
    assert SB.read_allowed("/opt/homebrew/bin", stand_in_home)
    assert not SB.read_allowed("/private/tmp/x", stand_in_home)
    assert SB.read_allowed(SB.CODETEAM_FILES[0])
    assert not SB.read_allowed(SB.CODETEAM_HOME / "bin")


# ---- no write grant outside the run folders ----------------------------------------------------------------

# The device files a run may write (no storage). The gate names them here, apart from the profile builder, so a
# grant added to the profile fails it until it is added here on purpose.
DEVICE_GRANTS = {'(literal "/dev/null")', '(literal "/dev/zero")', '(literal "/dev/tty")', '(literal "/dev/stdout")',
                 '(literal "/dev/stderr")', '(literal "/dev/dtracehelper")', '(subpath "/dev/fd")'}


# The pseudo-terminal devices, granted on purpose: the product's test watcher (scripts/moot-test-idle-watch.py) runs
# tests under openpty, which needs /dev/ptmx and the new /dev/ttysNNN read-write. Devices, no storage.
PTY_GRANTS = {'(literal "/dev/ptmx")', '(regex #"^/dev/ttys[0-9]+$")'}


def test_profile_grants_writes_only_in_run_folders(tmp_path):
    # The per-user folder grant (Swift's build service and xcrun) is the one storage grant beside the run folders,
    # named here on purpose: the production one from getconf, and a stand-in one beside the stand-in home.
    stand_in_user = str(tmp_path.parent / f"uservar-{secrets.token_hex(3)}")
    cases = [({}, _real_per_user_dir()),
             ({"home": tmp_path, "allowed_port": 9, "extra_deny": [tmp_path / "a"], "user_dir": stand_in_user},
              stand_in_user)]
    for kwargs, user_dir in cases:
        grants = _grants_after_global_deny(SB.build_profile(**kwargs), "file-write")
        per_user = f'(subpath "{user_dir}")'
        assert set(grants) <= DEVICE_GRANTS | PTY_GRANTS | {'(subpath (param "RUN_ROOT"))',
                                                            '(subpath (param "RUN_TMP"))', per_user}, grants
        assert per_user in grants, grants
        assert PTY_GRANTS <= set(grants), grants


def test_stand_in_cargo_bin_and_caches_not_writable(run_dirs, stand_in_home, stand_in_user_dir):
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    for rel in (".cargo/bin/rr-probe", ".cargo/registry/rr-probe", "Library/Caches/rr-probe",
                "Library/Developer/rr-probe", ".rustup/rr-probe"):
        res = _sbx(run_dirs, prof, "/usr/bin/touch", str(stand_in_home / rel))
        assert _refused(res), (rel, res)
        assert not (stand_in_home / rel).exists()


def test_device_writes_succeed(run_dirs):
    res = _sbx(run_dirs, SB.build_profile(), "/bin/sh", "-c", "echo x > /dev/null && echo y > /dev/stderr")
    assert res.returncode == 0, res.stderr
    assert res.stderr == "y\n"


# ---- the results folder is the parent's --------------------------------------------------------------------

def test_results_dir_not_writable(run_dirs):
    _base, _root, results, _tmp = run_dirs
    text = SB.build_profile()
    for name in ("result.json", "stream.jsonl"):
        assert _refused(_sbx(run_dirs, text, "/usr/bin/touch", str(results / name)))
        assert not (results / name).exists()
    assert "RESULTS_DIR" not in text
    assert SB.PARAMS == ("RUN_ROOT", "RUN_TMP")
