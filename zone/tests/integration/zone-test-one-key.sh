#!/bin/bash
# The zone-test-one record key carries PYTEST_ARGS, PYTEST_ADDOPTS and the test groups (GROUP's group=,
# CODETEAM_TEST_GROUP's test-group= when not unit; with kinds by name, a file or script DIR redirected to another named kind carries
# test-group=<kind> alone, and no group word when that kind is unit) and cmd= for a non-default ZONE_TEST_ONE_CMD; unset preserves the existing key byte for byte, and zone-tool
# receives it literally. A named direct script's gated case runs in integration, but skips with kinds off.
# A two-path DIR (the second path's test-one would fail) is refused (exit 2) and records nothing.
set -u
unset MAKEFILES MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES DIR CODETEAM_OWNS GROUP \
  CODETEAM_TEST_GROUP CODETEAM_KINDS_BY_NAME SWIFT_TEST_ARGS CARGO_TEST_ARGS PYTEST_ARGS PYTEST_ADDOPTS CLASS
for name in ${!ZONE_@}; do unset "$name"; done
here="$(cd "$(dirname "$0")/../../.." && pwd)"
zone_mk="$here/zone/zone.mk"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/repo" "$tmp/no-make"
git -C "$tmp/no-make" init -q
cat > "$tmp/repo/Makefile" <<MAKE
include $zone_mk
MAKE
cat > "$tmp/zone-tool" <<'STUB'
#!/bin/bash
if [ "${1:-}" = jin-team ]; then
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
STUB
chmod +x "$tmp/zone-tool"
printf '[land]\nroot_files = ["tao.toml"]\n' > "$tmp/non-jin.toml"
fail=0
run_key() {
  local branch=$1 label=$2 expected=$3 assignment=$4 out rc got group expected_group= skip_group=1 command_ok=1
  shift 4
  case "${1-}" in
    --expect-group=*) expected_group=${1#--expect-group=}; skip_group=0; shift ;;
  esac
  local makefile="$tmp/$branch/Makefile"
  if [ "$branch" = no-make ]; then makefile="$zone_mk"; fi
  out="$(env -i PATH="$PATH" HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" \
    KEY_MARK="$tmp/$label.key" PROBE_MARK="$tmp/$label.probe" ZONE_CHECK=0 "$assignment" \
    make -C "$tmp/$branch" -f "$makefile" --no-print-directory zone-test-one \
    DIR=pkg ZONE_TOOL="$tmp/zone-tool" ZONE_ROOT="$tmp/$branch" ZONE=z "$@" 2>&1)"; rc=$?
  got="$(cat "$tmp/$label.key" 2>/dev/null)"
  group="$(cat "$tmp/$label.key.group" 2>/dev/null)"
  if [[ $label = custom-hash-* ]] && [ "$(cat "$tmp/$label.key.command" 2>/dev/null)" != "$(printf '[%s]\n' sh -c 'echo a # b')" ]; then command_ok=0; fi
  if [ "$rc" -eq 0 ] && [ "$got" = "$expected" ] && [ "$command_ok" = 1 ] && [ ! -s "$tmp/$label.probe" ] && { [ "$skip_group" = 1 ] || [ "$group" = "$expected_group" ]; }; then
    echo "ok   $label"
  else
    echo "FAIL $label: exit $rc, got $got, expected $expected; command $(cat "$tmp/$label.key.command" 2>/dev/null), expected $(printf '[%s] ' sh -c 'echo a # b') for hash cases; group $group, expected $expected_group; probe $(cat "$tmp/$label.probe" 2>/dev/null); output: $out"
    fail=1
  fi
}
run_key repo a-repo-unset '[one pkg  ]' UNUSED=1
run_key repo b-repo-empty '[one pkg  ]' UNUSED=1 PYTEST_ARGS=
run_key repo c-repo-pytest '[one pkg   pytest=-k foo]' UNUSED=1 'PYTEST_ARGS=-k foo'
run_key repo repo-manifest-unset '[one pkg  ]' "CODETEAM_MANIFEST=$tmp/non-jin.toml"
run_key repo repo-manifest-pytest '[one pkg   pytest=-k foo]' "CODETEAM_MANIFEST=$tmp/non-jin.toml" 'PYTEST_ARGS=-k foo'
run_key repo d-repo-addopts-env '[one pkg   pytest-addopts=-k bar]' 'PYTEST_ADDOPTS=-k bar'
run_key repo e-repo-both-group '[one pkg   pytest=-k foo pytest-addopts=-k bar group=integration]' UNUSED=1 'PYTEST_ARGS=-k foo' 'PYTEST_ADDOPTS=-k bar' GROUP=integration
run_key repo f-repo-cargo '[one pkg  x]' UNUSED=1 CARGO_TEST_ARGS=x
run_key repo custom-command '[one pkg   cmd=c423f3e16ca5]' 'ZONE_TEST_ONE_CMD=echo $(DIR)'
hash_command='echo a # b'
hash_key="$(printf '%s' "$hash_command" | shasum -a 256 | cut -c1-12)"
run_key repo custom-hash-env "[one pkg   cmd=$hash_key]" "ZONE_TEST_ONE_CMD=$hash_command"
run_key repo custom-hash-command-line "[one pkg   cmd=$hash_key]" UNUSED=1 "ZONE_TEST_ONE_CMD=$hash_command"
run_key no-make g-no-make-unset '[one pkg owns=]' UNUSED=1
run_key no-make h-no-make-pytest '[one pkg owns= pytest=-k foo]' UNUSED=1 'PYTEST_ARGS=-k foo'
run_key no-make no-make-manifest-unset '[one pkg owns=]' "CODETEAM_MANIFEST=$tmp/non-jin.toml"
run_key no-make no-make-manifest-pytest '[one pkg owns= pytest=-k foo]' "CODETEAM_MANIFEST=$tmp/non-jin.toml" 'PYTEST_ARGS=-k foo'
run_key no-make i-no-make-whitespace '[one pkg owns= pytest=-k foo]' UNUSED=1 'PYTEST_ARGS=  -k   foo '
run_key no-make j-no-make-test-group '[one pkg owns= pytest=-k foo test-group=integration]' UNUSED=1 'PYTEST_ARGS=-k foo' CODETEAM_TEST_GROUP=integration
run_key no-make j2-no-make-unit-group-env '[one pkg owns=]' CODETEAM_TEST_GROUP=unit
run_key no-make j3-no-make-test-group-env '[one pkg owns= test-group=integration]' CODETEAM_TEST_GROUP=integration
run_key no-make j4-no-make-both-groups '[one pkg owns= group=integration test-group=integration]' CODETEAM_TEST_GROUP=integration GROUP=integration
run_key no-make k-no-make-addopts-env '[one pkg owns= pytest-addopts=-k bar]' 'PYTEST_ADDOPTS=-k bar'
run_key no-make b2-no-make-empty '[one pkg owns=]' UNUSED=1 PYTEST_ARGS=
run_key repo p-repo-addopts-empty-env '[one pkg  ]' PYTEST_ADDOPTS=
run_key no-make q-no-make-addopts-empty-env '[one pkg owns=]' PYTEST_ADDOPTS=
run_key repo r-repo-whitespace-only '[one pkg  ]' UNUSED=1 'PYTEST_ARGS=   '
run_key no-make l-double-quotes '[one pkg owns= pytest=-k "a or b"]' UNUSED=1 'PYTEST_ARGS=-k "a or b"'
run_key no-make m-single-quote "[one pkg owns= pytest=-k it's]" UNUSED=1 "PYTEST_ARGS=-k it's"
run_key no-make n-backticks '[one pkg owns= pytest=-k `echo x`]' UNUSED=1 'PYTEST_ARGS=-k `echo x`'
run_key repo kinds-on-env '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]' CODETEAM_KINDS_BY_NAME=1
run_key repo kinds-on-command '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]' UNUSED=1 CODETEAM_KINDS_BY_NAME=1
run_key repo kinds-on-listed '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]' CODETEAM_KINDS_BY_NAME=1 ZONE_TEST_KEY_VARS=CODETEAM_KINDS_BY_NAME
run_key no-make kinds-on-no-make '[one pkg owns= env:CODETEAM_KINDS_BY_NAME=1]' CODETEAM_KINDS_BY_NAME=1 --expect-group=unset
mkdir -p "$tmp/no-make/pkg/tests/integration/deep"
touch "$tmp/no-make/pkg/tests/integration/test_i.py" "$tmp/no-make/pkg/tests/integration/x.sh" "$tmp/no-make/pkg/tests/integration/deep/x.sh"
run_key no-make named-integration-file '[one pkg/tests/integration/test_i.py owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]' CODETEAM_KINDS_BY_NAME=1 DIR=pkg/tests/integration/test_i.py
run_key no-make named-integration-file-kinds-off '[one pkg/tests/integration/test_i.py owns=]' UNUSED=1 DIR=pkg/tests/integration/test_i.py
run_key no-make named-integration-deep-shell '[one pkg/tests/integration/deep/x.sh owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]' CODETEAM_KINDS_BY_NAME=1 DIR=pkg/tests/integration/deep/x.sh
run_key no-make named-integration-direct-shell '[one pkg/tests/integration/x.sh owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]' CODETEAM_KINDS_BY_NAME=1 --expect-group=integration DIR=pkg/tests/integration/x.sh
run_key no-make named-integration-direct-kinds-off '[one pkg/tests/integration/x.sh owns=]' UNUSED=1 DIR=pkg/tests/integration/x.sh
cat > "$tmp/no-make/pkg/tests/integration/gated.sh" <<'SCRIPT'
#!/bin/bash
if [ "${CODETEAM_TEST_GROUP:-}" = integration ]; then
  echo ran > "$GATED_MARK"
else
  echo skipped > "$GATED_MARK"
fi
SCRIPT
for row in 'gated-case-runs CODETEAM_KINDS_BY_NAME=1 ran' 'kinds-off-gated-case-skips UNUSED=1 skipped'; do
  read -r label assignment expected <<< "$row"
  out="$(env -i PATH="$PATH" HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" \
    RECORD_MARK="$tmp/$label.record" GATED_MARK="$tmp/$label.mark" ZONE_CHECK=0 "$assignment" \
    make -C "$tmp/no-make" -f "$zone_mk" --no-print-directory zone-test-one \
    DIR=pkg/tests/integration/gated.sh 'ZONE_TEST_ONE_CMD=bash $(DIR)' \
    ZONE_TOOL="$tmp/zone-tool" ZONE_ROOT="$tmp/no-make" ZONE=z 2>&1)"; rc=$?
  got="$(cat "$tmp/$label.mark" 2>/dev/null)"
  if [ "$rc" -eq 0 ] && [ "$(cat "$tmp/$label.record" 2>/dev/null)" = PASS ] && [ "$got" = "$expected" ]; then
    echo "ok   $label"
  else
    echo "FAIL $label: exit $rc, got $got, expected $expected; output: $out"
    fail=1
  fi
done
touch "$tmp/no-make/pkg/tests/integration/land-x.py"
run_key no-make named-integration-direct-script '[one pkg/tests/integration/land-x.py owns= test-group=integration env:CODETEAM_KINDS_BY_NAME=1]' CODETEAM_KINDS_BY_NAME=1 --expect-group=integration DIR=pkg/tests/integration/land-x.py
run_key repo kinds-empty '[one pkg  ]' CODETEAM_KINDS_BY_NAME=
run_key repo kinds-zero '[one pkg  ]' CODETEAM_KINDS_BY_NAME=0
run_key repo kinds-yes '[one pkg  ]' CODETEAM_KINDS_BY_NAME=yes
run_key repo kinds-trimmed '[one pkg   env:CODETEAM_KINDS_BY_NAME=1]' 'CODETEAM_KINDS_BY_NAME= 1 '

mkdir -p "$tmp/repo/pkg" "$tmp/repo/bad"
cat >> "$tmp/repo/Makefile" <<'MAKE'
test-one:
	@test "$(DIR)" != bad
MAKE
out="$(env -i PATH="$PATH" HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" \
  RECORD_MARK="$tmp/multi-dir.record" ZONE_CHECK=0 \
  make -C "$tmp/repo" --no-print-directory zone-test-one 'DIR=pkg bad' \
  ZONE_TOOL="$tmp/zone-tool" ZONE_ROOT="$tmp/repo" ZONE=z 2>&1)"
rc=$?
if [ "$rc" = 2 ] && [[ $out == *'DIR takes one path'* ]] && [ ! -e "$tmp/multi-dir.record" ]; then
  echo 'ok   multi-dir-failing-second'
else
  echo "FAIL multi-dir-failing-second: exit $rc, want 2 and no record; output: $out"
  fail=1
fi
out="$(env -i PATH="$PATH" HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" \
  KEY_MARK="$tmp/command-line-group.key" ZONE_CHECK=0 CODETEAM_KINDS_BY_NAME=1 \
  make -C "$tmp/no-make" -f "$zone_mk" --no-print-directory zone-test-one \
  DIR=pkg/tests/integration/test_i.py CODETEAM_TEST_GROUP=unit \
  ZONE_TOOL="$tmp/zone-tool" ZONE_ROOT="$tmp/no-make" ZONE=z 2>&1)"
rc=$?
if [ "$rc" = 2 ] && [ ! -e "$tmp/command-line-group.key" ] && [[ $out == *'CODETEAM_TEST_GROUP=integration'* ]]; then
  echo 'ok   command-line-group-refused'
else
  echo "FAIL command-line-group-refused: exit $rc, want 2, no key and CODETEAM_TEST_GROUP=integration; output: $out"
  fail=1
fi
printf '[land]\nroot_files = ["jin.toml"]\n' > "$tmp/jin.toml"
touch "$tmp/jin.toml.fail"
for label in jin-probe-failure; do
  out="$(env -i PATH="$PATH" HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" \
    CODETEAM_MANIFEST="$tmp/jin.toml" PROBE_MARK="$tmp/$label.probe" KEY_MARK="$tmp/$label.key" \
    ZONE_CHECK=0 ZONE_TEST_ONE_CMD=true \
    make -C "$tmp/repo" --no-print-directory zone-test-one DIR=pkg \
    ZONE_TOOL="$tmp/zone-tool" ZONE_ROOT="$tmp/repo" ZONE=z 2>&1)"; rc=$?
  if [ "$rc" -ne 0 ] && [[ $out == *'jin-team probe failed'* ]] && [ ! -e "$tmp/$label.key" ]; then
    echo "ok   $label"
  else
    echo "FAIL $label: exit $rc, want nonzero, probe error, and no key; key $(cat "$tmp/$label.key" 2>/dev/null); output: $out"
    fail=1
  fi
done
exit "$fail"
