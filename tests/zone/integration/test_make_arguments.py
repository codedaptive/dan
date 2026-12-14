"""GNU make argument and key contracts. The probe records argv before any job can start."""
import hashlib
import os
import shlex

from dan.testing.receipt_team import make_manifest

from zone.conftest import run, write_tree

TARGETS = """\
zone-test-plain||zone-test|rec|
zone-test-n||-n zone-test|none|
zone-test-t||-t zone-test|none|
zone-test-q||-q zone-test|none|
zone-test-dry-run||--dry-run zone-test|none|
zone-test-ignore-n-in-value||zone-test CARGO_TEST_ARGS=-n|rec|
zone-test-s||-s zone-test|rec|
zone-test-one-plain||zone-test-one DIR=pkg|rec|
zone-test-one-n||-n zone-test-one DIR=pkg|none|
zone-test-one-t||-t zone-test-one DIR=pkg|none|
zone-test-one-q||-q zone-test-one DIR=pkg|none|
zone-test-one-dry-run||--dry-run zone-test-one DIR=pkg|none|
zone-test-one-ignore-n-in-value||zone-test-one DIR=pkg CARGO_TEST_ARGS=-n|rec|
zone-test-one-s||-s zone-test-one DIR=pkg|rec|
15 zone-test submits class full||zone-test|has|job submit --class full
16 zone-test-one submits class dev||zone-test-one DIR=pkg|has|job submit --class dev
17 zone-test-one with CLASS=post submits class post||zone-test-one DIR=pkg CLASS=post|has|job submit --class post
18 warm with no lane worktree or exchange warms from the tree itself||warm|warm|warm --from $W --target cargo-target
19 warm in a lane session warms from the lane's worktree|CODETEAM_SWT=/x/lane|warm|warm|warm --from /x/lane --target cargo-target
20 a named variable left unset keeps the key byte for byte||zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=MOOT_X|plain|
21 set on make's command line, it keys the record||zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=MOOT_X MOOT_X=1|has|--key one pkg   env:MOOT_X=1 |
22 set in the environment, it keys the record too|MOOT_X=1|zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=MOOT_X|has|env:MOOT_X=1
23 the repo's own Makefile can name it, after zone.mk||-f Makefile.decl zone-test-one DIR=pkg MOOT_X=1|has|env:MOOT_X=1
24 zone-test gets no salt without it||zone-test ZONE_TEST_KEY_VARS=MOOT_X|lacks|--salt
25 and the word as its salt with it||zone-test ZONE_TEST_KEY_VARS=MOOT_X MOOT_X=1|has|--salt env:MOOT_X=1 |
26 kinds on command line adds the suite salt||zone-test CODETEAM_KINDS_BY_NAME=1|has|--salt env:CODETEAM_KINDS_BY_NAME=1 |
27 kinds in the environment adds the suite salt|CODETEAM_KINDS_BY_NAME=1|zone-test|has|--salt env:CODETEAM_KINDS_BY_NAME=1 |
28 listing kinds does not duplicate the suite salt|CODETEAM_KINDS_BY_NAME=1|zone-test ZONE_TEST_KEY_VARS=CODETEAM_KINDS_BY_NAME|has|--salt env:CODETEAM_KINDS_BY_NAME=1 --
29 empty kinds keeps the suite arguments||zone-test CODETEAM_KINDS_BY_NAME=|suite|
30 zero kinds keeps the suite arguments||zone-test CODETEAM_KINDS_BY_NAME=0|suite|
31 yes kinds keeps the suite arguments||zone-test CODETEAM_KINDS_BY_NAME=yes|suite|
32 an empty RIT selector keeps the key byte for byte||zone-test-one DIR=pkg CODETEAM_RIT_SELECTOR=|plain|
33 a RIT selector in the environment keys the record|CODETEAM_RIT_SELECTOR=rit_|zone-test-one DIR=pkg|has|--key one pkg   env:CODETEAM_RIT_SELECTOR=rit_ |
34 listed in ZONE_TEST_KEY_VARS it keys the record once|CODETEAM_RIT_SELECTOR=rit_|zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=CODETEAM_RIT_SELECTOR|once|CODETEAM_RIT_SELECTOR
35 it comes after the kinds word|CODETEAM_RIT_SELECTOR=rit_|zone-test-one DIR=pkg CODETEAM_KINDS_BY_NAME=1|has|env:CODETEAM_KINDS_BY_NAME=1 env:CODETEAM_RIT_SELECTOR=rit_ |
36 it salts the suite|CODETEAM_RIT_SELECTOR=rit_|zone-test|has|--salt env:CODETEAM_RIT_SELECTOR=rit_ |
37 zone-clean removes DerivedData||zone-clean|gone|DerivedData
check-no-group||zone-check DIR=pk/A|equal|check --all-groups pk/A
check-env-group|GROUP=integration|zone-check DIR=pk/A|equal|check --all-groups pk/A
check-env-test-group|CODETEAM_TEST_GROUP=integration|zone-check DIR=pk/A|equal|check --all-groups pk/A
check-explicit-group||zone-check DIR=pk/A GROUP=integration|equal|check pk/A
zone-check-target||zone-check DIR=pkg TARGET=x86_64-unknown-linux-gnu|target|x86_64-unknown-linux-gnu
zone-check-target-single-quote||zone-check DIR=pkg TARGET=x'y|target|x'y
"""
KEYS = [
    ['repo', 'a-repo-unset', '[one pkg  ]', 'UNUSED=1'],
    ['repo', 'b-repo-empty', '[one pkg  ]', 'UNUSED=1', 'PYTEST_ARGS='],
    ['repo', 'c-repo-pytest', '[one pkg   pytest=-k foo]', 'UNUSED=1', 'PYTEST_ARGS=-k foo'],
    ['repo', 'repo-manifest-unset', '[one pkg  ]', 'CODETEAM_MANIFEST=$tmp/non-jin.toml'],
    ['repo', 'repo-manifest-pytest', '[one pkg   pytest=-k foo]', 'CODETEAM_MANIFEST=$tmp/non-jin.toml', 'PYTEST_ARGS=-k foo'],
    ['repo', 'd-repo-addopts-env', '[one pkg   pytest-addopts=-k bar]', 'PYTEST_ADDOPTS=-k bar'],
    ['repo', 'e-repo-both-group', '[one pkg   pytest=-k foo pytest-addopts=-k bar group=integration]', 'UNUSED=1', 'PYTEST_ARGS=-k foo', 'PYTEST_ADDOPTS=-k bar', 'GROUP=integration'],
    ['repo', 'f-repo-cargo', '[one pkg  x]', 'UNUSED=1', 'CARGO_TEST_ARGS=x'],
    ['repo', 'custom-command', '[one pkg   cmd=c423f3e16ca5]', 'ZONE_TEST_ONE_CMD=echo $(DIR)'],
    ['repo', 'custom-hash-env', '[one pkg   cmd=$hash_key]', 'ZONE_TEST_ONE_CMD=$hash_command'],
    ['repo', 'custom-hash-command-line', '[one pkg   cmd=$hash_key]', 'UNUSED=1', 'ZONE_TEST_ONE_CMD=$hash_command'],
    ['no-make', 'g-no-make-unset', '[one pkg owns=]', 'UNUSED=1'],
    ['no-make', 'h-no-make-pytest', '[one pkg owns= pytest=-k foo]', 'UNUSED=1', 'PYTEST_ARGS=-k foo'],
    ['no-make', 'no-make-manifest-unset', '[one pkg owns=]', 'CODETEAM_MANIFEST=$tmp/non-jin.toml'],
    ['no-make', 'no-make-manifest-pytest', '[one pkg owns= pytest=-k foo]', 'CODETEAM_MANIFEST=$tmp/non-jin.toml', 'PYTEST_ARGS=-k foo'],
    ['no-make', 'i-no-make-whitespace', '[one pkg owns= pytest=-k foo]', 'UNUSED=1', 'PYTEST_ARGS=  -k   foo '],
    ['no-make', 'j-no-make-test-group', '[one pkg owns= pytest=-k foo test-group=integration]', 'UNUSED=1', 'PYTEST_ARGS=-k foo', 'CODETEAM_TEST_GROUP=integration'],
    ['no-make', 'j2-no-make-unit-group-env', '[one pkg owns=]', 'CODETEAM_TEST_GROUP=unit'],
    ['no-make', 'j3-no-make-test-group-env', '[one pkg owns= test-group=integration]', 'CODETEAM_TEST_GROUP=integration'],
    ['no-make', 'j4-no-make-both-groups', '[one pkg owns= group=integration test-group=integration]', 'CODETEAM_TEST_GROUP=integration', 'GROUP=integration'],
    ['no-make', 'k-no-make-addopts-env', '[one pkg owns= pytest-addopts=-k bar]', 'PYTEST_ADDOPTS=-k bar'],
    ['no-make', 'b2-no-make-empty', '[one pkg owns=]', 'UNUSED=1', 'PYTEST_ARGS='],
    ['repo', 'p-repo-addopts-empty-env', '[one pkg  ]', 'PYTEST_ADDOPTS='],
    ['no-make', 'q-no-make-addopts-empty-env', '[one pkg owns=]', 'PYTEST_ADDOPTS='],
    ['repo', 'r-repo-whitespace-only', '[one pkg  ]', 'UNUSED=1', 'PYTEST_ARGS=   '],
    ['no-make', 'l-double-quotes', '[one pkg owns= pytest=-k "a or b"]', 'UNUSED=1', 'PYTEST_ARGS=-k "a or b"'],
    ['no-make', 'm-single-quote', "[one pkg owns= pytest=-k it's]", 'UNUSED=1', "PYTEST_ARGS=-k it's"],
    ['no-make', 'n-backticks', '[one pkg owns= pytest=-k `echo x`]', 'UNUSED=1', 'PYTEST_ARGS=-k `echo x`'],
    ['repo', 'kinds-on-env', '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME=1'],
    ['repo', 'kinds-on-command', '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]', 'UNUSED=1', 'CODETEAM_KINDS_BY_NAME=1'],
    ['repo', 'kinds-on-listed', '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME=1', 'ZONE_TEST_KEY_VARS=CODETEAM_KINDS_BY_NAME'],
    ['no-make', 'kinds-on-no-make', '[one pkg owns= env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME=1', '--expect-group=unset'],
    ['no-make', 'named-integration-file', '[one pkg/tests/integration/test_i.py owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME=1', 'DIR=pkg/tests/integration/test_i.py'],
    ['no-make', 'named-integration-file-kinds-off', '[one pkg/tests/integration/test_i.py owns=]', 'UNUSED=1', 'DIR=pkg/tests/integration/test_i.py'],
    ['no-make', 'named-integration-deep-shell', '[one pkg/tests/integration/deep/x.sh owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME=1', 'DIR=pkg/tests/integration/deep/x.sh'],
    ['no-make', 'named-integration-direct-shell', '[one pkg/tests/integration/x.sh owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME=1', '--expect-group=integration', 'DIR=pkg/tests/integration/x.sh'],
    ['no-make', 'named-integration-direct-kinds-off', '[one pkg/tests/integration/x.sh owns=]', 'UNUSED=1', 'DIR=pkg/tests/integration/x.sh'],
    ['no-make', 'named-integration-direct-script', '[one pkg/tests/integration/land-x.py owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME=1', '--expect-group=integration', 'DIR=pkg/tests/integration/land-x.py'],
    ['repo', 'kinds-empty', '[one pkg  ]', 'CODETEAM_KINDS_BY_NAME='],
    ['repo', 'kinds-zero', '[one pkg  ]', 'CODETEAM_KINDS_BY_NAME=0'],
    ['repo', 'kinds-yes', '[one pkg  ]', 'CODETEAM_KINDS_BY_NAME=yes'],
    ['repo', 'kinds-trimmed', '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]', 'CODETEAM_KINDS_BY_NAME= 1 '],
]
PROBE = r"""#!/bin/bash
if [ "${1:-}" = jin-team ]; then
  if [ -n "${REAL_ZONE_TOOL:-}" ]; then exec "$REAL_ZONE_TOOL" jin-team; fi
  printf 'jin-team\n' >> "$PROBE_MARK"
  if [ -f "${CODETEAM_MANIFEST:-}.fail" ]; then
    echo 'jin-team probe failed' >&2
    exit 3
  fi
  exit 1
fi
if [ -n "${RECORD_MARK:-}" ]; then
  while [ "$1" != -- ]; do shift; done
  shift
  if "$@"; then echo PASS > "$RECORD_MARK"; else echo FAIL > "$RECORD_MARK"; fi
  exit 0
fi
while [ "$#" -gt 0 ]; do
  if [ "$1" = --key ]; then
    shift
    printf '[%s]\n' "$1" > "$KEY_MARK"
    printf '%s' "${CODETEAM_TEST_GROUP-unset}" > "$KEY_MARK.group"
    while [ "$#" -gt 0 ] && [ "$1" != -- ]; do shift; done
    shift
    printf '[%s]\n' "$@" > "$KEY_MARK.command"
    exit 0
  fi
  shift
done
exit 1
"""
GATED = """#!/bin/bash
if [ "${CODETEAM_TEST_GROUP:-}" = integration ]; then
  echo ran > "$GATED_MARK"
else
  echo skipped > "$GATED_MARK"
fi
"""


def test_make_arguments(root, tmp_path):
    include = root / "zone/zone.mk"
    mark = tmp_path / "mark"
    tool = tmp_path / "zone-tool"
    tool.write_text('#!/bin/bash\necho "$*" >> "$MARK"\n'
                    'if [ "${ZONE_CHECK_TARGET+x}" = x ]; then printf "%s" "$ZONE_CHECK_TARGET" > "$MARK.target"; fi\n')
    tool.chmod(0o700)
    env = dict(PATH=os.environ["PATH"], TMPDIR=str(tmp_path), HOME=str(tmp_path), MARK=str(mark))
    for suffix, decl in (("", ""), (".decl", "ZONE_TEST_KEY_VARS = MOOT_X\n")):
        (tmp_path / ("Makefile" + suffix)).write_text(f"include {include}\n{decl}test-one:\n\t@true\n")

    def make(args, extra=""):
        for path in (mark, mark.with_suffix(".target")):
            path.unlink(missing_ok=True)
        variables = dict(word.split("=", 1) for word in extra.split())
        result = run(["make", "--no-print-directory", f"ZONE_TOOL={tool}", f"ZONE_ROOT={tmp_path}",
                      "ZONE=z", "ZONE_TEST=true", "WARM_BUILD=0", *args.split()], tmp_path, env | variables)
        return result.returncode, mark.read_text().rstrip("\n") if mark.exists() else ""

    plain = make("zone-test-one DIR=pkg")[1]
    suite = make("zone-test")[1]
    for row in TARGETS.splitlines():
        label, extra, args, op, want, *_ = row.replace("$W", str(tmp_path)).split("|")
        if op == "gone":
            write_tree(tmp_path, {want + "/file": "data"})
        code, received = make(args, extra)
        if op == "target":
            assert code == 0 and received == "check pkg", label
            assert mark.with_suffix(".target").read_text() == want
        elif op == "equal":
            assert code == 0 and received == want, (label, received, want)
        elif op == "gone":
            assert not (tmp_path / want).exists()
        else:
            checks = {"rec": bool(received), "none": not received, "has": want in received,
                      "lacks": want not in received, "once": received.count(want) == 1,
                      "warm": code == 0 and want in received, "plain": received == plain, "suite": received == suite}
            assert checks[op], (label, received, want, code)

    tool.write_text(PROBE)
    write_tree(tmp_path, {"repo/Makefile": f"include {include}\n", "non-jin.toml": '[land]\nroot_files = ["tao.toml"]\n',
                          "no-make/pkg/tests/integration/gated.sh": GATED,
                          **{"no-make/pkg/tests/integration/" + name: "" for name in
                             ("test_i.py", "land-x.py", "x.sh", "deep/x.sh")}})
    run(["git", "init", "-q"], tmp_path / "no-make", env, check=True)
    command = "echo a # b"
    digest = hashlib.sha256(command.encode()).hexdigest()[:12]

    def one(branch, label, assignment, *args, **extra):
        repo = tmp_path / branch
        key = tmp_path / (label + ".key")
        manifest = repo / "Makefile" if branch == "repo" else include
        words = [word.replace("$tmp", str(tmp_path)).replace("$hash_command", command) for word in (assignment, *args)]
        variables = dict([words[0].split("=", 1)], KEY_MARK=str(key), PROBE_MARK=str(tmp_path / (label + ".probe")),
                         ZONE_CHECK="0", **extra)
        result = run(["make", "-f", str(manifest), "--no-print-directory", "zone-test-one", "DIR=pkg",
                      f"ZONE_TOOL={tool}", f"ZONE_ROOT={repo}", "ZONE=z", *words[1:]], repo, env | variables)
        return result, key

    for branch, label, expected, assignment, *args in KEYS:
        group = args.pop(0).split("=")[1] if args and args[0].startswith("--expect-group=") else None
        result, key = one(branch, label, assignment, *args)
        assert result.returncode == 0, (label, result.stderr)
        assert key.read_text().rstrip("\n") == expected.replace("$hash_key", digest), label
        assert not key.with_suffix(".probe").exists() or not key.with_suffix(".probe").read_bytes()
        if group is not None:
            assert key.with_suffix(".key.group").read_text() == group
        if label.startswith("custom-hash-"):
            assert key.with_suffix(".key.command").read_text().splitlines() == ["[sh]", "[-c]", f"[{command}]"]

    for assignment, expected in [("CODETEAM_KINDS_BY_NAME=1", "ran"), ("UNUSED=1", "skipped")]:
        record, marker = tmp_path / (expected + ".record"), tmp_path / expected
        result, _ = one("no-make", expected, assignment, "DIR=pkg/tests/integration/gated.sh",
                        "ZONE_TEST_ONE_CMD=bash $(DIR)", RECORD_MARK=str(record), GATED_MARK=str(marker))
        assert result.returncode == 0 and record.read_text().strip() == "PASS", result.stderr
        assert marker.read_text().strip() == expected

    for name in ("pkg", "bad"):
        (tmp_path / "repo" / name).mkdir()
    with (tmp_path / "repo/Makefile").open("a") as out:
        out.write('test-one:\n\t@test "$(DIR)" != bad\n')
    record = tmp_path / "multi.record"
    result, _ = one("repo", "multi", "UNUSED=1", "DIR=pkg bad", RECORD_MARK=str(record))
    assert result.returncode == 2 and "DIR takes one path" in result.stdout + result.stderr and not record.exists()
    result, key = one("no-make", "refusal", "CODETEAM_KINDS_BY_NAME=1", "DIR=pkg/tests/integration/test_i.py",
                      "CODETEAM_TEST_GROUP=unit")
    assert result.returncode == 2 and not key.exists() and "CODETEAM_TEST_GROUP=integration" in result.stdout + result.stderr
    write_tree(tmp_path, {"jin.toml": '[land]\nroot_files = ["jin.toml"]\n', "jin.toml.fail": ""})
    result, key = one("repo", "failed", f"CODETEAM_MANIFEST={tmp_path}/jin.toml", "ZONE_TEST_ONE_CMD=true")
    assert result.returncode != 0 and "jin-team probe failed" in result.stdout + result.stderr and not key.exists()

    # Observe exactly what Make submits. The real jin-team probe reads the same manifest as the unit cases.
    lane = tmp_path / "repo"
    marker = tmp_path / "stale-ran"
    with (lane / "Makefile").open("w") as out:
        out.write(f"include {include}\ntest-one:\n\ttouch {shlex.quote(str(marker))}\n")
    for style, jin, override in (("inline", True, False), ("inline", True, True), ("multiline", True, False),
                                 ("tilde", True, False), ("inline", False, False), ("comment", False, True)):
        team = tmp_path / "team.toml"
        team.write_text(make_manifest(jin, style))
        settings = dict(CODETEAM_MANIFEST="~/team.toml" if style == "tilde" else str(team),
                        REAL_ZONE_TOOL=str(root / "bin/zone-tool"), CODETEAM_HOME=str(root))
        if override:
            settings["ZONE_TEST_ONE_CMD"] = f"touch {shlex.quote(str(marker))}"
        if not jin:
            settings["RECORD_MARK"] = str(record)
        marker.unlink(missing_ok=True)
        targets = [("zone", "validation")]
        if jin and style == "inline" and not override:
            targets.extend((".", group) for group in ("unit", "integration", "validation"))
        for directory, group in targets:
            result, key = one("repo", "selection", "UNUSED=1", f"DIR={directory}", f"GROUP={group}", **settings)
            assert result.returncode == 0, result.stdout + result.stderr
            assert marker.exists() is (not jin)
            if jin:
                assert key.with_suffix(".key.command").read_text().splitlines() == [
                    "[sh]", "[-c]", f"[{tool} test-one {directory}]"
                ]
            else:
                assert record.read_text().strip() == "PASS"
