"""rr.sandbox: under the built profile the network is closed but for one TCP port, name lookup and unix sockets in
the run folders; the home folder is unreadable but for its allowlist; nothing is writable but the run root, the run
temp folder, the T and C folders of the per-user folder (/private/var/folders/<..>/T and C, for Swift's build service
and xcrun; the rest of the per-user folder stays read-only) and device files; the results folder is not among them;
the pseudo-terminal devices (/dev/ptmx and /dev/ttysNNN) are readable and writable, except every /dev/ttysNNN that
existed when the profile was built, which layer 9 denies read and write (a terminal of another session); the
answer-bearing trees are unreadable; the codeteam files the clone's make needs (zone.mk) are readable.

Unit profile-text and guard checks pass fixed per-user folders, so they run no getconf process. Integration cases
run real `sandbox-exec` probes on this machine (plain cat, touch, ls, a short Python socket client, a pty open, and
`xcrun --show-sdk-path` and `swift --version`, no package build; no model). These probes build the profile either
with production values (home /Users/bob, port 8317 and the real per-user folder) or, where a test needs to plant files
or listeners, with a stand-in home under pytest's tmp_path, a per-user folder beside it and an ephemeral port. Run
folders go under /private/tmp/rrtest-<hex>/, never /private/tmp/rr-* (a live round's run roots).
"""
import ast
import inspect
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import _integration_only
from rr import sandbox as SB

THIS_FILE = Path(__file__).resolve()
# Profile-text checks need an absolute per-user folder outside the denied trees, not a getconf lookup.
PROFILE_USER_DIR = "/private/var/folders/rrtest/profile-user"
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
    """A run root, a results folder and a run temp folder under /private/tmp/rrtest-<hex>/, deleted at teardown. One level
    under /private/tmp like a real run's folders (the profile denies /private/tmp whole, so the run-folder parameters
    are what lets the run in), but never /private/tmp/rr-*, where a live round keeps its run roots."""
    base = Path("/private/tmp") / f"rrtest-{secrets.token_hex(4)}"
    root, results, tmp = base / "root", base / "results", base / "t"
    root.mkdir(parents=True)
    tmp.mkdir()
    results.mkdir()
    yield base, root, results, tmp
    shutil.rmtree(base, ignore_errors=True)


def _sbx(dirs, profile_text: str, *argv, env: dict | None = None) -> subprocess.CompletedProcess:
    """Run argv under profile_text with the run folders as parameters, starting in the run root (a run starts in its
    clone, inside the root). The argv is built here rather than by SB.sandbox_argv so that RESULTS_DIR can be passed
    too, naming the run's results folder: a profile that granted the results folder by parameter would then let a
    write there through, and test_results_dir_not_writable sees it. `env` is the child's environment (None: this
    process's)."""
    base, root, results, tmp = dirs
    prof = base / f"p-{secrets.token_hex(3)}.sb"
    prof.write_text(profile_text)
    return subprocess.run([SB.SANDBOX_EXEC, "-f", str(prof), "-D", f"RUN_ROOT={root}", "-D", f"RUN_TMP={tmp}",
                           "-D", f"RESULTS_DIR={results}", *argv], capture_output=True, text=True, timeout=30,
                          cwd=root, env=env)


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

@_integration_only
def test_denied_tree_read_fails(run_dirs):
    # This test file sits in team-codeteam under ~/devlop, beside the answers.
    assert SB.DEVLOP in THIS_FILE.parents, "the tests run from a checkout under ~/devlop"
    assert THIS_FILE.read_text()                        # readable outside the sandbox
    res = _sbx(run_dirs, SB.build_profile(), "/bin/cat", str(THIS_FILE))
    assert _refused(res), res


@_integration_only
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


@_integration_only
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


@_integration_only
def test_claude_projects_listing_fails(run_dirs):
    d = SB.HOME / ".claude" / "projects"
    if not d.is_dir():
        pytest.skip("no ~/.claude/projects")
    assert _refused(_sbx(run_dirs, SB.build_profile(), "/bin/ls", str(d)))


@_integration_only
def test_run_root_read_and_write_succeed(run_dirs):
    _base, root, _results, _tmp = run_dirs
    f = root / "brief.md"
    f.write_text("the brief\n")
    res = _sbx(run_dirs, SB.build_profile(), "/bin/cat", str(f))
    assert res.returncode == 0, res.stderr
    assert res.stdout == "the brief\n"
    assert _sbx(run_dirs, SB.build_profile(), "/usr/bin/touch", str(root / "written")).returncode == 0
    assert (root / "written").exists()


@_integration_only
def test_zone_mk_read_succeeds(run_dirs):
    zone_mk = SB.CODETEAM_HOME / "zone" / "zone.mk"
    if not zone_mk.is_file():
        pytest.skip("no codeteam checkout")
    res = _sbx(run_dirs, SB.build_profile(), "/bin/cat", str(zone_mk))
    assert res.returncode == 0, res.stderr
    assert "zone-test-one" in res.stdout


@_integration_only
def test_write_outside_run_folders_fails(run_dirs):
    base, _root, _results, _tmp = run_dirs
    outside = base / "outside"               # elsewhere under /private/tmp/rrtest-*: not this run's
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
    text = SB.build_profile(user_dir=PROFILE_USER_DIR)
    for p in (root, results, tmp):
        assert str(p) not in text
    assert text == SB.build_profile(user_dir=PROFILE_USER_DIR)


def test_profile_refuses_quote_in_path():
    with pytest.raises(ValueError):
        SB.build_profile(extra_deny=['/private/tmp/a"b'], user_dir=PROFILE_USER_DIR)


# ---- the per-user folder (Swift's build service and xcrun write under /var/folders/<..>/T and C) and the pty devices

# The pseudo-terminal rule, written out here rather than read from SB.PTY_RULE, so a change to it fails here until it
# is made on purpose (the profile is a fingerprinted text).
PTY_RULE = '(allow file-read* file-write* file-ioctl (literal "/dev/ptmx") (regex #"^/dev/ttys[0-9]+$"))\n'
# Layer 9 of the profile template (ttys=None): the deny block holding the one stand-in literal, which run.py's setup
# replaces by the ttys it lists; the fingerprint is taken over the template.
TTY_TEMPLATE_BLOCK = '(deny file-read* file-write*\n  (literal "@TTYS@")\n)\n'
# Run in the sandbox: open the tty named in argv[1] with the one os.O_* mode named in argv[2] (O_NOCTTY: never make it
# the probe's controlling terminal). Prints the outcome; exit 1 on refusal, with the errno text the sandbox gives.
OPEN_TTY = ("import os,sys\n"
            "try:\n"
            " os.close(os.open(sys.argv[1], getattr(os, sys.argv[2]) | os.O_NOCTTY))\n"
            "except OSError as e:\n"
            " print('refused:', e.strerror); sys.exit(1)\n"
            "print('opened')\n")
OPENPTY = "import os; m, s = os.openpty(); print(os.ttyname(s))"


def _after_pty(text: str) -> str:
    """The profile text after the one pty rule line (layer 9)."""
    assert text.count(PTY_RULE) == 1, text[-400:]
    return text.split(PTY_RULE, 1)[1]


def test_default_profile_ends_with_per_user_t_c_then_pty_then_tty_block():
    # Proves the default home and port profile's tail with a fixed per-user folder: its T and C write rule,
    # directly followed by the pty rule, then layer 9's comment line and template deny block. T and C survive the
    # global write deny; the whole per-user folder is not granted, and layer 3's comment accounts for these grants.
    d = PROFILE_USER_DIR
    text = SB.build_profile(user_dir=d)
    assert '\n(allow file-write* (subpath "%s/T") (subpath "%s/C"))\n' % (d, d) + PTY_RULE in text, text[-500:]
    tail = _after_pty(text).splitlines(keepends=True)
    assert tail[0].startswith(";; 9."), tail
    assert "".join(tail[1:]) == TTY_TEMPLATE_BLOCK, tail
    grants = _grants_after_global_deny(text, "file-write")
    assert f'(subpath "{d}/T")' in grants and f'(subpath "{d}/C")' in grants, grants
    assert f'(subpath "{d}")' not in grants, grants
    assert ";; 3. no writes anywhere but device files (and the run folders, layer 6)" not in text


def test_tty_block_lists_given_ttys_last():
    # Proves layer 9 with listed ttys: one literal per tty, in the order given, in a deny of read and write that is
    # the profile's last rule, directly after the pty rule (SBPL: the last matching rule wins, so the deny overrides
    # the pty rule's allow for exactly these devices), and the text ends with the block's `)`.
    ttys = ["/dev/ttys900", "/dev/ttys901"]
    text = SB.build_profile(ttys=ttys, user_dir=PROFILE_USER_DIR)
    tail = _after_pty(text).splitlines(keepends=True)
    assert tail[0].startswith(";; 9."), tail
    assert "".join(tail[1:]) == ('(deny file-read* file-write*\n  (literal "/dev/ttys900")\n'
                                 '  (literal "/dev/ttys901")\n)\n'), tail
    rules = _rules(text)
    assert rules[-1] == ("deny", ["file-read*", "file-write*"],
                         ['(literal "/dev/ttys900")', '(literal "/dev/ttys901")']), rules[-1]
    assert '(literal "/dev/ptmx")' in rules[-2][2], rules[-2]


def test_tty_template_stand_in_empty_list_and_bad_names():
    # Proves the layer-9 forms: the template (ttys=None) holds the stand-in literal after the pty rule; an empty
    # list leaves the comment line alone (no deny block, and the text ends with that line); a name that is not a
    # /dev/ttysNNN is refused rather than written into the profile.
    assert SB.TTY_STANDIN == "@TTYS@"
    assert SB.TTY_RE.pattern == "^/dev/ttys[0-9]+$"
    assert '(literal "@TTYS@")' in _after_pty(SB.build_profile(user_dir=PROFILE_USER_DIR))
    empty = _after_pty(SB.build_profile(ttys=[], user_dir=PROFILE_USER_DIR))
    assert empty.startswith(";; 9.") and empty.count("\n") == 1 and empty.endswith("\n"), empty
    assert "(deny file-read* file-write*" not in empty
    for bad in (["/dev/ttys1;x"], ["/dev/null"], ["/dev/ttys1", "/dev/ttysa"], ['/dev/ttys1")'], ["ttys001"]):
        with pytest.raises(ValueError):
            SB.build_profile(ttys=bad, user_dir=PROFILE_USER_DIR)


def test_tty_name_with_trailing_newline_refused():
    # Proves the tty check is a full match: Python's `$` also matches before a trailing newline, so
    # TTY_RE.match("/dev/ttys1\n") succeeds; a name with a newline must still be refused, not written into the profile.
    with pytest.raises(ValueError):
        SB.build_profile(ttys=["/dev/ttys1\n"], user_dir=PROFILE_USER_DIR)


def test_existing_ttys_lists_only_ttys_digits(tmp_path):
    # Proves existing_ttys takes entries named ttys + digits only (not ttysX, ttys1a, tty0 or ptmx), as full paths,
    # sorted; and on the real /dev every entry it lists is a /dev/ttysNNN.
    for name in ("ttys12", "ttysX", "ttys1a", "tty0", "ptmx", "ttys000"):
        (tmp_path / name).write_text("")
    assert SB.existing_ttys(str(tmp_path)) == [str(tmp_path / "ttys000"), str(tmp_path / "ttys12")]
    real = SB.existing_ttys()
    assert real and all(SB.TTY_RE.match(t) for t in real), real


@_integration_only
def test_existing_tty_denied_new_pty_allowed(run_dirs):
    # Proves K-22: the held tty is denied in all three open modes, while the run can open a different new pty.
    # Deny only the held tty: another process closing a listed tty frees its number, and the kernel gives the
    # lowest free number to the next openpty, so a whole-system list can deny the run's own new pty by chance.
    # Holding this tty open keeps its number from being reused throughout the test.
    try:
        m, s = os.openpty()
    except OSError as e:
        pytest.skip(f"no pty available outside the sandbox: {e}")
    try:
        name = os.ttyname(s)
        # getattr and the signature check let a builder without layer 9 reach the refusal assertion rather than
        # fail on a missing existing_ttys function or ttys parameter.
        lister = getattr(SB, "existing_ttys", None)
        if lister:
            assert name in lister(), f"held tty {name!r} is missing from existing_ttys()"
        with_ttys = "ttys" in inspect.signature(SB.build_profile).parameters
        prof = SB.build_profile(ttys=[name]) if with_ttys else SB.build_profile()
        for mode in ("O_RDWR", "O_RDONLY", "O_WRONLY"):
            res = _sbx(run_dirs, prof, PY, "-I", "-c", OPEN_TTY, name, mode)
            assert res.returncode == 1 and "refused: Operation not permitted" in res.stdout, (mode, res)
        new = _sbx(run_dirs, prof, PY, "-I", "-c", OPENPTY)
        assert new.returncode == 0 and new.stdout.startswith("/dev/ttys"), new
        assert new.stdout.strip() != name, (new.stdout, name)
    finally:
        os.close(s)
        os.close(m)


RUN_PY = THIS_FILE.parent.parent / "run.py"


def _calls_to(fn: ast.AST, name: str) -> list[ast.Call]:
    """Calls in fn to a function named `name`, called bare or as an attribute (SB.build_profile)."""
    return [n for n in ast.walk(fn) if isinstance(n, ast.Call) and
            ((isinstance(n.func, ast.Name) and n.func.id == name) or
             (isinstance(n.func, ast.Attribute) and n.func.attr == name))]


def _fingerprint_profile_problems(source: str) -> list[str]:
    """What is wrong with how run.py's source hands the profile to the fingerprint (empty: nothing). In the function
    calling harness_texts, its profile argument (second positional or sandbox_profile=) must be a name, every
    assignment to that name must be a build_profile call without ttys (neither ttys= nor a fifth positional), and
    the same function must also build a profile with ttys= (the run's own, layer 9 filled in)."""
    fns = [f for f in ast.walk(ast.parse(source)) if isinstance(f, ast.FunctionDef) and _calls_to(f, "harness_texts")]
    if len(fns) != 1:
        return [f"harness_texts is called in {len(fns)} functions, not one"]
    fn = fns[0]
    problems = []
    for call in _calls_to(fn, "harness_texts"):
        kw = {k.arg: k.value for k in call.keywords}
        arg = call.args[1] if len(call.args) > 1 else kw.get("sandbox_profile")
        if not isinstance(arg, ast.Name):
            problems.append(f"line {call.lineno}: the profile argument is not a name")
            continue
        values = [a.value for a in ast.walk(fn) if isinstance(a, ast.Assign) and
                  any(isinstance(t, ast.Name) and t.id == arg.id for t in a.targets)]
        if not values:
            problems.append(f"line {call.lineno}: {arg.id} is never assigned in {fn.name}")
        for v in values:
            if not (isinstance(v, ast.Call) and v in _calls_to(v, "build_profile")):
                problems.append(f"line {v.lineno}: {arg.id} is not bound to a build_profile call")
            elif len(v.args) > 4 or any(k.arg == "ttys" for k in v.keywords):
                problems.append(f"line {v.lineno}: {arg.id} is a build_profile call with ttys")
    if not any(any(k.arg == "ttys" for k in c.keywords) for c in _calls_to(fn, "build_profile")):
        problems.append(f"{fn.name} builds no profile with ttys=")
    return problems


def test_fingerprint_takes_the_profile_template():
    # Proves (R2-A05) run.py fingerprints the profile template, not the run's tty-expanded profile, so the
    # fingerprint does not depend on which terminals are open at setup. Read from run.py's source (ast): no function
    # of run.py short of the whole setup computes the fingerprint, and the setup is not run here.
    assert _fingerprint_profile_problems(RUN_PY.read_text()) == []


def test_fingerprint_profile_check_catches_expanded_profile():
    # Proves the check above is not vacuous: run.py's source with the tty-expanded profile handed to harness_texts,
    # or with the template built with ttys, fails it.
    src = RUN_PY.read_text()
    call = "harness_texts(S.VERDICT_ONLY_LINE, template, disallowed)"
    built = "template = SB.build_profile(home, SB.MINILLM_PORT, extra)"
    assert call in src and built in src
    assert _fingerprint_profile_problems(src.replace(call, call.replace("template", "profile_text")))
    assert _fingerprint_profile_problems(src.replace(built, built[:-1] + ", ttys=ttys)"))


@_integration_only
def test_probe_child_is_session_leader_with_null_stdin(run_dirs):
    # Proves SB.probe starts its child in a new session with stdin from /dev/null, so the probe has no controlling
    # terminal (layer 3 grants /dev/tty, which would otherwise reach the terminal the setup runs in).
    base, root, _results, tmp = run_dirs
    prof = base / "probe.sb"
    prof.write_text(SB.build_profile(ttys=SB.existing_ttys()))
    res = SB.probe(prof, root, tmp, [PY, "-I", "-c", "import os; print(os.getsid(0) == os.getpid(), "
                                     "os.fstat(0).st_rdev == os.stat('/dev/null').st_rdev)"], cwd=root)
    assert res.returncode == 0, res
    assert res.stdout.split() == ["True", "True"], res


@_integration_only
def test_per_user_writes_only_in_t_and_c(run_dirs):
    # Proves K-23: under the production profile a write in the per-user folder's T and C goes through, while one in
    # its 0/ folder or in the per-user folder itself is refused and leaves no file.
    d = Path(_real_per_user_dir())
    text = SB.build_profile()
    name = f"rr-write-probe-{secrets.token_hex(3)}"
    allowed = [d / "T" / name, d / "C" / name]
    refused = [d / name] + ([d / "0" / name] if (d / "0").is_dir() else [])
    try:
        for p in allowed:
            res = _sbx(run_dirs, text, "/usr/bin/touch", str(p))
            assert res.returncode == 0 and p.exists(), (p, res)
        for p in refused:
            res = _sbx(run_dirs, text, "/usr/bin/touch", str(p))
            assert _refused(res), (p, res)
            assert not p.exists(), p
    finally:
        for p in allowed + refused:
            if p.exists():
                p.unlink()


@_integration_only
@pytest.mark.parametrize("argv", [["/usr/bin/xcrun", "--show-sdk-path"], ["/usr/bin/swift", "--version"]])
def test_swift_tools_run_without_cache_errors(run_dirs, argv):
    # Proves xcrun and swift still work with writes narrowed to T and C: each exits 0 and prints no cache-file or
    # permission error (xcrun exits 0 even when it cannot save its lookup cache, so the exit code alone cannot tell).
    # The environment is a run's: HOME and TMPDIR in the run folders. No package build.
    _base, root, _results, tmp = run_dirs
    (root / "home").mkdir()
    env = dict(os.environ, HOME=str(root / "home"), TMPDIR=f"{tmp}/")
    res = _sbx(run_dirs, SB.build_profile(), *argv, env=env)
    assert res.returncode == 0, res
    assert "couldn't create cache file" not in res.stderr, res.stderr
    assert "Operation not permitted" not in res.stderr, res.stderr


@_integration_only
def test_openpty_succeeds_under_profile(run_dirs):
    # Proves a sandboxed process can open a pseudo-terminal (the product's test watcher runs tests under one).
    res = _sbx(run_dirs, SB.build_profile(), PY, "-I", "-c",
               "import os; m, s = os.openpty(); print(os.ttyname(s))")
    assert res.returncode == 0, res
    assert res.stdout.startswith("/dev/ttys"), res


@_integration_only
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
    d = PROFILE_USER_DIR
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

@_integration_only
def test_tcp_to_own_loopback_port_refused(run_dirs):
    # The production profile (port 8317 only): a listener this test opened on an ephemeral loopback port, like the
    # live moot estate on 127.0.0.1:4242, cannot be reached.
    s, port = _listener()
    try:
        res = _sbx(run_dirs, SB.build_profile(), PY, "-I", "-c", CLIENT, "tcp", str(port))
    finally:
        s.close()
    assert _refused(res), res


@_integration_only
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


@_integration_only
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
    grants = _grants_after_global_deny(SB.build_profile(user_dir=PROFILE_USER_DIR), "network")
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


@_integration_only
@pytest.mark.parametrize("rel", [".ssh/id_x", ".config/gh/hosts.yml", "Documents/note.txt", "Library/Caches/c.bin",
                                 "Library/Developer/d.bin", ".cargo/registry/r.txt", ".cargo/config.toml"])
def test_stand_in_home_read_refused(run_dirs, stand_in_home, stand_in_user_dir, rel):
    assert (stand_in_home / rel).read_text()            # readable outside the sandbox
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    assert _refused(_sbx(run_dirs, prof, "/bin/cat", str(stand_in_home / rel)))


@_integration_only
@pytest.mark.parametrize("rel", ["", ".ssh", ".config", ".config/gh", "Library"])
def test_stand_in_home_listing_refused(run_dirs, stand_in_home, stand_in_user_dir, rel):
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    assert _refused(_sbx(run_dirs, prof, "/bin/ls", str(stand_in_home / rel)))


@_integration_only
def test_stand_in_home_allowlist_readable(run_dirs, stand_in_home, stand_in_user_dir):
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    for rel in (".rustup/settings.toml", ".cargo/bin/tool", ".local/share/claude/versions/1.0"):
        res = _sbx(run_dirs, prof, "/bin/cat", str(stand_in_home / rel))
        assert res.returncode == 0, (rel, res.stderr)


@_integration_only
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
# tests under openpty, which needs /dev/ptmx and the new /dev/ttysNNN read-write. Devices, no storage. The ttys that
# existed at setup are denied again by layer 9, after this grant (test_tty_block_lists_given_ttys_last).
PTY_GRANTS = {'(literal "/dev/ptmx")', '(regex #"^/dev/ttys[0-9]+$")'}


def test_profile_grants_writes_only_in_run_folders(tmp_path):
    # Proves the per-user grant (Swift's build service and xcrun) is T and C only, the one storage grant beside
    # the run folders. Check both the default home with a fixed per-user folder and a stand-in home with its own
    # per-user folder; neither whole per-user folder is granted.
    stand_in_user = str(tmp_path.parent / f"uservar-{secrets.token_hex(3)}")
    cases = [({"user_dir": PROFILE_USER_DIR}, PROFILE_USER_DIR),
             ({"home": tmp_path, "allowed_port": 9, "extra_deny": [tmp_path / "a"], "user_dir": stand_in_user},
              stand_in_user)]
    for kwargs, user_dir in cases:
        grants = _grants_after_global_deny(SB.build_profile(**kwargs), "file-write")
        per_user = {f'(subpath "{user_dir}/T")', f'(subpath "{user_dir}/C")'}
        assert set(grants) <= DEVICE_GRANTS | PTY_GRANTS | per_user | {'(subpath (param "RUN_ROOT"))',
                                                                       '(subpath (param "RUN_TMP"))'}, grants
        assert per_user <= set(grants), grants
        assert f'(subpath "{user_dir}")' not in grants, grants
        assert PTY_GRANTS <= set(grants), grants


@_integration_only
def test_stand_in_cargo_bin_and_caches_not_writable(run_dirs, stand_in_home, stand_in_user_dir):
    prof = SB.build_profile(home=stand_in_home, user_dir=stand_in_user_dir)
    for rel in (".cargo/bin/rr-probe", ".cargo/registry/rr-probe", "Library/Caches/rr-probe",
                "Library/Developer/rr-probe", ".rustup/rr-probe"):
        res = _sbx(run_dirs, prof, "/usr/bin/touch", str(stand_in_home / rel))
        assert _refused(res), (rel, res)
        assert not (stand_in_home / rel).exists()


@_integration_only
def test_device_writes_succeed(run_dirs):
    res = _sbx(run_dirs, SB.build_profile(), "/bin/sh", "-c", "echo x > /dev/null && echo y > /dev/stderr")
    assert res.returncode == 0, res.stderr
    assert res.stderr == "y\n"


# ---- the results folder is the parent's --------------------------------------------------------------------

@_integration_only
def test_results_dir_not_writable(run_dirs):
    _base, _root, results, _tmp = run_dirs
    text = SB.build_profile()
    for name in ("result.json", "stream.jsonl"):
        assert _refused(_sbx(run_dirs, text, "/usr/bin/touch", str(results / name)))
        assert not (results / name).exists()
    assert "RESULTS_DIR" not in text
    assert SB.PARAMS == ("RUN_ROOT", "RUN_TMP")
