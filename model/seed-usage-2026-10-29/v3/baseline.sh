# Freeze team-moot's v1 baseline (CTX1 window, 16:12 onward) before the move to v2. Re-run just before the switch.
cd "$(dirname "$0")"
D="baseline-moot-v1-$(date +%Y-%m-%dT%H%M)"; mkdir -p "$D"
python3 -I spend.py > "$D/spend.log" 2>&1
python3 -I reqtree.py && cp reqtree.out reqtree.csv "$D/"
TEAM=moot WIN=2026-10-25T16:12, OUT="$D/watchprobe-ctx1.out" python3 -I watchprobe.py
python3 -I ctxtypes.py && cp ctxtypes.out "$D/"
python3 -I idlecache.py && cp idlecache.out "$D/"
python3 -I waitprobe.py && cp waitprobe.out "$D/"
TEAM=moot WIN=2026-10-25T16:12, python3 -I teamshape.py && cp teamshape-moot.out "$D/"
python3 -I calibrate.py > /dev/null && cp calibration.csv effort-curve.txt "$D/" 2>/dev/null
cp slices.csv "$D/"
cp -R "$D" ~/devlop/codeteam/scratchpad/usage/v3/
echo "BASELINE-DONE $D"
