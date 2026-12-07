#!/bin/bash
# The lane's zwt and wo copies remain walled; lead jj commands use their target folder.
# Validation only (a full drive: R-29, R-33 item 1): every case runs the real zone-guard hook as a subprocess on real git fixtures.
# The guard comes before the environment loop below, which unsets CODETEAM_TEST_GROUP with the other CODETEAM_* variables.
# Run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/zone-guard-jj-folders.sh
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  echo "skip zone-guard-jj-folders.sh: runs the real zone-guard hook as a subprocess on real git fixtures: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/zone-guard-jj-folders.sh"
  exit 0
fi
for v in $(compgen -e); do
    case "$v" in CODETEAM_*|CT_*|GIT_*|PYTHON*) unset "$v" ;; esac
done
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
set -e
source "$(dirname "$0")/zone-guard-setup.sh"
T="$root/scratchpad/zone-guard-jj-folders-$$"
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

    for cmd in 'diff' 'log' 'status' 'st' 'commit -m x' 'ci -m x' 'absorb' 'resolve'; do
        expect 0 Bash "{\"command\":\"jj $cmd\"}" "$Z" "$kind jj $cmd own zwt"
        expect 0 Bash "{\"command\":\"jj $cmd\"}" "$R" "$kind jj $cmd own wo"
        expect 2 Bash "{\"command\":\"jj $cmd\"}" "$OZ" "$kind jj $cmd other zwt"
        expect 2 Bash "{\"command\":\"jj $cmd\"}" "$OR" "$kind jj $cmd other wo"
    done
    expect 0 Bash '{"command":"jj status"}' "$Z/$(dirname "$own_path")" "$kind jj status own zwt subfolder"
    expect 2 Bash "{\"command\":\"jj -R $OZ status\"}" "$Z" "$kind jj -R other zwt status"
    expect 2 Bash "{\"command\":\"jj --repository=$OR diff\"}" "$Z" "$kind jj --repository other wo diff"
    expect 2 Bash "{\"command\":\"jj -R$OZ log\"}" "$Z" "$kind jj attached -R other zwt log"
    expect 2 Bash "{\"command\":\"jj status -R $OZ\"}" "$Z" "$kind jj status trailing -R other zwt"
    expect 0 Bash "{\"command\":\"jj -R $R commit -m x\"}" "$OZ" "$kind jj -R own wo from other zwt"
    expect 2 Bash "{\"command\":\"jj -R=$OZ status\"}" "$Z" "$kind jj -R= other zwt from own zwt"
    expect 2 Bash "{\"command\":\"jj -R=$OZ status\"}" /tmp "$kind jj -R= other zwt from outside"
    expect 0 Bash "{\"command\":\"jj -R=$R diff\"}" "$OZ" "$kind jj -R= own wo from other zwt"
    expect 2 Bash "{\"command\":\"jj -R zwt/$other st\"}" "$TX" "$kind jj relative -R other zwt"
    expect 0 Bash "{\"command\":\"jj -R zwt/$lane st\"}" "$TX" "$kind jj relative -R own zwt"
    expect 2 Bash '{"command":"jj --config ui.editor=false --color never --at-op @ status"}' "$OZ" "$kind jj global value options other zwt"
    expect 2 Bash '{"command":"jj --no-pager --ignore-working-copy log"}' "$OR" "$kind jj global flags other wo"
    expect 2 Bash "{\"command\":\"cd $OZ && jj status\"}" "$Z" "$kind jj after cd other zwt"
    expect 2 Bash "{\"command\":\"env -C $OZ jj diff\"}" "$Z" "$kind jj env -C other zwt"
    expect 0 Bash '{"command":"jj status"}' /tmp "$kind jj outside protected folders"

    for cmd in 'bookmark list' 'workspace list' 'rebase -b x -o y' 'git fetch' 'squash'; do
        expect 0 Bash "{\"command\":\"jj $cmd\"}" "$OZ" "$kind reserved jj $cmd other zwt"
        expect 0 Bash "{\"command\":\"jj $cmd\"}" "$OR" "$kind reserved jj $cmd other wo"
    done
    expect 0 Bash '{"command":"jj new"}' "$OZ" "$kind unlisted jj new other zwt"

    if [ "$kind" = walled ]; then
        # S-21 joins request-record lookup and jj routing to the real pretool
        # process. These are hook inputs, not executed jj commands.
        mkdir -p "$R/.jj" "$TX/land/wo"
        printf '{"tree":"%s","workspace":"rwt-r1","bookmark":"zone/zone","zone_boundary":"1111111111111111111111111111111111111111"}\n' "$R" > "$TX/land/wo/r1.json"
        exact="{\"command\":\"jj absorb --into '1111111111111111111111111111111111111111..@'\"}"
        expect 0 Bash "$exact" "$R/zone" "S-21 own commits allowed in request subfolder" ""
        expect 2 Bash "{\"command\":\"jj --config x=y absorb --into '1111111111111111111111111111111111111111..@'\"}" "$R" "S-21 config refuses with exact safe command" "$R" "jj absorb --into '1111111111111111111111111111111111111111..@'"
        expect 2 Bash "{\"command\":\"jj absorb --into 'zone/zone..@'\"}" "$R" "S-21 old bookmark range refused" "$R" "jj absorb --into '1111111111111111111111111111111111111111..@'"
        rm "$TX/land/wo/r1.json"
        expect 2 Bash "$exact" "$R" "S-21 missing record named in refusal" "$R" "$TX/land/wo/r1.json"
    fi
done

echo "  $PASS passed, $FAIL failed"
if [ "$FAIL" -ne 0 ]; then
    printf 'Failing cases:\n' >&2
    printf '%s\n' "${failures[@]}" >&2
    exit 1
fi
