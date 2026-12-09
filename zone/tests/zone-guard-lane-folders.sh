#!/bin/bash
# The lane's zwt and wo copies remain walled.
# Validation only (a full drive: R-29, R-33 item 1): every case runs the real zone-guard hook as a subprocess on real git fixtures.
# The guard comes before the environment loop below, which unsets CODETEAM_TEST_GROUP with the other CODETEAM_* variables.
# Run this script with CODETEAM_TEST_GROUP=validation through make zone-test-one.
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  echo "skip $0: runs the real zone-guard hook as a subprocess on real git fixtures: validation group only (R-29)"
  exit 0
fi
for v in $(compgen -e); do
    case "$v" in CODETEAM_*|CT_*|GIT_*|PYTHON*) unset "$v" ;; esac
done
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
set -e
source "$(dirname "$0")/zone-guard-setup.sh"
T="$root/scratchpad/zone-guard-folder-walls-$$"
mkdir -p "$T"
trap 'rm -rf "$T"' EXIT
export GIT_CEILING_DIRECTORIES="$T" CODETEAM_HOME="$root"
failures=()
expect() {
    local wanted="$1" tool="$2" input="$3" cwd="$4" name="$5" got
    if printf '{"tool_name":"%s","tool_input":%s,"cwd":"%s"}\n' "$tool" "$input" "$cwd" | /opt/homebrew/bin/python3 "$G" pretool >/dev/null 2>"$T/hook-stderr"; then
        got=0
    else
        got=$?
    fi
    # Optional tokens name the actionable command or record; an empty token requires empty stderr.
    local stderr_ok=1 token
    shift 5
    for token in "$@"; do
        if [ -z "$token" ]; then [ ! -s "$T/hook-stderr" ] || stderr_ok=0
        else grep -Fq -- "$token" "$T/hook-stderr" || stderr_ok=0; fi
    done
    if [ "$got" = "$wanted" ] && [ "$stderr_ok" = 1 ]; then
        PASS=$((PASS+1)); echo "  PASS $name"
    else
        FAIL=$((FAIL+1)); failures+=("  FAIL $name (exit $got, wanted $wanted)")
        echo "${failures[${#failures[@]}-1]}"
        if [ "$#" -gt 0 ]; then
            printf '    stderr was: %s\n' "$(<"$T/hook-stderr")"
        fi
    fi
}

for kind in zoned walled; do
    TX="$T/$kind/team-x"
    if [ "$kind" = zoned ]; then
        lane=AKit; other=BKit; zone=packages/kits/AKit
        own_path=packages/kits/AKit/x; other_path=packages/kits/BKit/x
        lanes='{"lanes":{"AKit":{"path":"packages/kits/AKit"},"BKit":{"path":"packages/kits/BKit"}}}'
    else
        lane=zone; other=cli; zone=.
        own_path=zone/x; other_path=bin/codeteam/x
        lanes='{"lanes":{"zone":{"path":".","owns":["zone","share"]},"cli":{"path":".","owns":["bin/codeteam","docs"]}}}'
    fi
    W="$TX/workcrews/$lane/repo-$lane"
    Z="$TX/zwt/$lane"; OZ="$TX/zwt/$other"
    R="$TX/wo/$lane/r1"; OR="$TX/wo/$other/r1"
    M="$T/missing-$kind/team-x"
    MW="$M/workcrews/$lane/repo-$lane"
    mkdir -p "$TX/team" "$M/team"
    printf '%s\n' "$lanes" > "$TX/team/team.json"
    printf '%s\n' "$lanes" > "$M/team/team.json"
    printf 'product = "codeteam"\n' > "$T/$kind.toml"
    for repo in "$W" "$Z" "$OZ" "$R" "$OR" "$MW"; do
        mkdir -p "$repo/$(dirname "$own_path")" "$repo/$(dirname "$other_path")"
        echo x > "$repo/$own_path"
        echo x > "$repo/$other_path"
        git -C "$repo" init -q
        git -C "$repo" add "$own_path" "$other_path"
    done
    export CODETEAM_ZONE="$zone" CODETEAM_SESSION="$lane" CODETEAM_SWT="$W" CODETEAM_MANIFEST="$T/$kind.toml"

    expect 0 Edit "{\"file_path\":\"$Z/$own_path\"}" "$W" "$kind own zwt zone edit"
    expect 0 Bash "{\"command\":\"echo y > $Z/$own_path\"}" "$W" "$kind own zwt zone shell write"
    expect 2 Edit "{\"file_path\":\"$Z/$other_path\"}" "$W" "$kind own zwt other zone edit"
    expect 2 Edit "{\"file_path\":\"$OZ/$own_path\"}" "$W" "$kind other zwt edit"
    expect 2 Edit "{\"file_path\":\"$TX/zwt/${lane}X/$own_path\"}" "$W" "$kind lookalike zwt edit"
    expect 2 Edit "{\"file_path\":\"$TX/zwt/notes.txt\"}" "$W" "$kind zwt parent file edit"
    CODETEAM_SWT="$MW" expect 0 Edit "{\"file_path\":\"$M/zwt/$lane/$own_path\"}" "$MW" "$kind missing own zwt zone edit"
    CODETEAM_SWT="$MW" expect 2 Edit "{\"file_path\":\"$M/zwt/$lane/$other_path\"}" "$MW" "$kind missing own zwt other zone edit"
    # The zoned lane's wo and standing-tree edits are zone-guard-wo-trees.sh's; the walled lane's are checked here.
    if [ "$kind" = walled ]; then
        expect 0 Edit "{\"file_path\":\"$R/$own_path\"}" "$W" "$kind control own wo zone edit"
        expect 2 Edit "{\"file_path\":\"$OR/$own_path\"}" "$W" "$kind control other wo edit"
        expect 0 Edit "{\"file_path\":\"$W/$own_path\"}" "$W" "$kind control standing zone edit"
    fi
    if [ "$kind" = zoned ]; then
        expect 0 Bash "{\"command\":\"make zone-test-one DIR=$zone\"}" "$Z" "$kind own zwt make"
        expect 2 Bash "{\"command\":\"make zone-test-one DIR=$zone\"}" "$OZ" "$kind other zwt make"
    fi
done

echo "  $PASS passed, $FAIL failed"
if [ "$FAIL" -ne 0 ]; then
    printf 'Failing cases:\n' >&2
    printf '%s\n' "${failures[@]}" >&2
    exit 1
fi
