#!/bin/bash
# Test group passthrough and record isolation without a queue or runner, in one scratch git repo.
# 1. test-one passes CODETEAM_TEST_GROUP to a child, but drops CODETEAM_MANIFEST and HERDR_SESSION.
# 3. A unit PASS record cannot answer an integration key.
# 4. Key parsing excludes test-group words while preserving real filters.
# 5. Key group extraction returns sorted group words, or an empty tuple.
# 6. A retry guard accepts a later narrower PASS only when its groups match the FAIL; a ccjin team has no
#    whole-rerun lock, so a FAIL never locks its retry.
# 7. A recorded FAIL answers a --cached run only for the command it ran: the same code with a corrected
#    command runs (Orc-Codeteam-jj #4069, D386), and the same command is still answered.
# zone.mk's test-group key words are rows of zone-test-one-key.sh.
# Cases 1 and 7 are validation group only (R-29, R-33 item 1: each runs a real zone-tool child that runs a real test
# child in a committed git fixture): outside it they print a skip line instead (CODETEAM_TEST_GROUP=validation runs
# them, or GROUP=validation when CODETEAM_TEST_GROUP is unset or empty).
set -u
# The group is read before the unset, in zone-tool's order (CODETEAM_TEST_GROUP, else GROUP, else unit): the unset
# keeps the outer value out of every case (case 1 sets its own), and the outer value still picks which cases run.
test_group="${CODETEAM_TEST_GROUP:-${GROUP:-unit}}"
# Case 6 tests a non-ccjin team's lock; an outer ccjin manifest turns it off.
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES DIR MAKEFILES CODETEAM_ZONE CODETEAM_OWNS CODETEAM_MANIFEST \
      ZONE ZONE_ROOT ZONE_TOOL ZONE_TEST ZONE_TEST_FLAGS CODETEAM_BUILDQ_TICKET CODETEAM_SLOT_HELD \
      CODETEAM_LANDING CODETEAM_TEST_GROUP CODETEAM_KINDS_BY_NAME GROUP ZONE_CHECK_CMD CLASS ZONE_MK_LOADED \
      SWIFT_TEST_ARGS CARGO_TEST_ARGS ZONE_TEST_ONE_CMD ZONE_TEST_ONE_FLAGS
here="$(cd "$(dirname "$0")/../.." && pwd)"
py=/opt/homebrew/bin/python3
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/stub" && printf '#!/bin/sh\nexit 0\n' > "$tmp/stub/tmutil" && chmod +x "$tmp/stub/tmutil"
export CODETEAM_HOME="$here" PYTHONDONTWRITEBYTECODE=1 PATH="$tmp/stub:$PATH" GIT_CEILING_DIRECTORIES="$tmp" ZONE_CHECK=0
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1: $2"; fail=1; }
validation_only() {  # validation_only WHAT: outside the validation group, print the case's skip line and return 1
  [ "$test_group" = validation ] && return 0
  echo "skip $1: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/zone-test-group.sh"
  return 1
}

A="$tmp/a"
mkdir -p "$A/envpkg/tests" "$A/pkg" && printf 'scratch\n' > "$A/pkg/README"
printf 'test\n' > "$A/pkg/test_x.py"  # case 6's FAIL names it; the whole-run guard locks only on a path that exists
printf '__pycache__/\n.pytest_cache/\n' > "$A/.gitignore"
cat > "$A/envpkg/tests/env.sh" <<'SH'
#!/bin/bash
printf 'group=%s\nmanifest=%s\nsession=%s\n' "${CODETEAM_TEST_GROUP-unset}" "${CODETEAM_MANIFEST-unset}" "${HERDR_SESSION-unset}"
SH
git -C "$A" init -q && git -C "$A" add -A && git -C "$A" -c user.email=t@t -c user.name=t commit -qm init \
  --trailer 'Agent: repo-orchestrator' --trailer 'Model: claude-opus-5-5' --trailer 'Effort: xhigh'

if validation_only '1 child receives group and no manifest or session'; then
  out="$(cd "$A" && env CODETEAM_TEST_GROUP=integration CODETEAM_MANIFEST=secret HERDR_SESSION=secret "$here/bin/zone-tool" test-one envpkg 2>&1)"; rc=$?
  if [ "$rc" -eq 0 ] && grep -qx 'group=integration' <<<"$out" && grep -qx 'manifest=unset' <<<"$out" && grep -qx 'session=unset' <<<"$out"
  then ok '1 child receives group and no manifest or session'
  else bad '1 child receives group and no manifest or session' "exit $rc; output: $(tr '\n' '|' <<<"$out")"; fi
fi

"$py" -I - "$here" "$A" <<'PY' || fail=1
import json, os, pathlib, sys
sys.path[:0] = [sys.argv[1] + '/share', sys.argv[1] + '/zone', sys.argv[1] + '/lib']
from zone_tool._key_groups import _key_groups
from zone_tool._key_parts import _key_parts
from zone_tool.guard_run import guard_run
from zone_tool.record_hit import record_hit
from zone_tool.record_path import record_path
root, failed = pathlib.Path(sys.argv[2]), False
os.environ['ZONE_CHECK'] = '0'
for name in ('CODETEAM_BUILDQ_TICKET', 'CODETEAM_LANDING'):
    os.environ.pop(name, None)
def save(key, result, time, **more):
    record_path(root, key).write_text(json.dumps({'key': key, 'result': result, 'time': time, **more}))
def check(label, condition):
    global failed
    print(('ok   ' if condition else 'FAIL ') + label + ('' if condition else ': assertion failed'))
    failed |= not condition
unit, integration = 'one pkg owns=', 'one pkg owns= test-group=integration'
check('3 unit and integration record paths differ', record_path(root, unit) != record_path(root, integration))
save(unit, 'PASS', '2026-01-01T00:00:00', hash=record_hit(root, unit, '', None)[2], salt='')
check('3 unit PASS answers its own key', record_hit(root, unit, '', None)[0] is not None)
check('3 unit PASS does not answer integration key', record_hit(root, integration, '', None)[0] is None)
for label, got, want in (
        ('4 group metadata is not a filter', _key_parts(integration), ('one', 'pkg', [])),
        ('4 real filters survive group metadata', _key_parts('one pkg --filter x test-group=integration')[2], ['--filter', 'x']),
        ('5 sorted group words', _key_groups('one pkg owns= group=integration test-group=integration'),
         ('group=integration', 'test-group=integration')),
        ('5 no group words', _key_groups(unit), ())):
    check(label, got == want)
save(unit, 'FAIL', '2026-01-01T00:00:00', tail=['pkg/test_x.py'])
for label, narrow, unlocks in (('6 different group PASS does not unlock retry', 'one pkg/test_x.py owns= test-group=integration', False),
                               ('6 same group PASS unlocks retry', 'one pkg/test_x.py owns=', True)):
    save(narrow, 'PASS', '2026-01-02T00:00:00', tail=[])
    refusal = guard_run(root, unit, 'test-hash', False)
    check(label, refusal is None if unlocks else 'REFUSED' in (refusal or ''))
    record_path(root, narrow).unlink()
manifest = root.parent / 'ccjin.toml'
manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
os.environ['CODETEAM_MANIFEST'] = str(manifest)
narrow = 'one pkg/test_x.py owns= test-group=integration'
save(narrow, 'PASS', '2026-01-02T00:00:00', tail=[])
check('6 ccjin team: a FAIL does not lock its retry', guard_run(root, unit, 'test-hash', False) is None)
os.environ.pop('CODETEAM_MANIFEST')
record_path(root, narrow).unlink()
sys.exit(1 if failed else 0)
PY

if validation_only '7 a recorded FAIL answers --cached only for its own command'; then
  key7='one pkg/x.py test-group=validation'
  run7() { out="$(cd "$A" && "$here/bin/zone-tool" test --cached --key "$key7" -- sh -c "echo $1; exit $2" 2>&1)"; rc=$?; }
  run7 wrong-invocation 1
  run7 corrected-ran 0
  if [ "$rc" -eq 0 ] && grep -qx 'corrected-ran' <<<"$out"; then ok '7 a corrected command runs on the same code'
  else bad '7 a corrected command runs on the same code' "exit $rc; output: $(tr '\n' '|' <<<"$out")"; fi
  run7 corrected-ran 0
  if [ "$rc" -eq 0 ] && grep -q 'already recorded' <<<"$out" && ! grep -qx 'corrected-ran' <<<"$out"
  then ok '7 the same command is answered from its record'
  else bad '7 the same command is answered from its record' "exit $rc; output: $(tr '\n' '|' <<<"$out")"; fi
fi
exit "$fail"
