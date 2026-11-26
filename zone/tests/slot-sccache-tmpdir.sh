#!/bin/bash
# The sccache path gets a durable TMPDIR; incremental rustc keeps the caller's.
. "$(dirname "$0")/buildq-lib"
trap 'rm -rf "$tmp"' EXIT

mkdir -p "$tmp/caller"
rmdir "$tmp/caller"
cat > "$tmp/stub" <<'SH'
#!/bin/sh
printf '%s\n' "$TMPDIR" > "$RECORD"
SH
chmod +x "$tmp/stub"

while IFS='|' read -r label expected; do
  case "$label" in
    # Any argument list without incremental= takes the sccache path; the stub stands in for the binary.
    sccache) set -- --help ;;
    incremental) set -- "$tmp/stub" -C incremental=/x ;;
  esac
  env -i PATH=/usr/bin:/bin HOME="$tmp" TMPDIR="$tmp/caller" \
    RECORD="$tmp/$label" CODETEAM_SCCACHE_BIN="$tmp/stub" \
    "$here/bin/sccache-wt/sccache" "$@" > /dev/null 2>&1
  rc=$?
  if [ "$rc" = 0 ] && [ -f "$tmp/$label" ] && [ "$(cat "$tmp/$label")" = "$expected" ] &&
     { [ "$label" != sccache ] || [ -d "$expected" ]; }; then
    ok "$label TMPDIR"
  else
    bad "$label TMPDIR" "expected $expected; exit $rc, recorded $(cat "$tmp/$label" 2>/dev/null || echo '<nothing>'), directory $([ -d "$expected" ] && echo present || echo absent)"
  fi
done <<EOF
sccache|$tmp/Library/Caches/codeteam-sccache-tmp
incremental|$tmp/caller
EOF
exit "$fail"
