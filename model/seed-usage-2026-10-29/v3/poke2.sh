cd "$(dirname "$0")"
rm -f poke2.out
python3 -I spend.py > /dev/null 2>&1
python3 -I erawatch.py > poke2.out 2>&1
python3 -I reqtree.py >> poke2.out 2>&1
python3 -I v2req.py >> poke2.out 2>&1
TEAM=moot WIN=2026-10-27T20:34, python3 -I teamshape.py >> poke2.out 2>&1
W_BEFORE=2026-10-25T16:12,2026-10-25T23:13 W_AFTER=2026-10-27T20:34, python3 -I ctxtypes.py >> poke2.out 2>&1
TEAM=moot WIN=2026-10-27T20:34, OUT=watchprobe-moot-v2.out python3 -I watchprobe.py >> poke2.out 2>&1
python3 -I stallcheck.py >> poke2.out 2>&1
python3 -I blocked.py >> poke2.out 2>&1
echo POKE2-DONE >> poke2.out
