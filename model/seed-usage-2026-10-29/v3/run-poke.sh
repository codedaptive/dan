cd "$(dirname "$0")"
rm -f poke.out
python3 -I spend.py > poke.out 2>&1
python3 -I erawatch.py >> poke.out 2>&1
python3 -I sweep.py >> poke.out 2>&1
python3 -I idlecache.py >> poke.out 2>&1
python3 -I waitprobe.py >> poke.out 2>&1
python3 -I ctxtypes.py >> poke.out 2>&1
python3 -I reqtree.py >> poke.out 2>&1
python3 -I delivered.py >> poke.out 2>&1
echo POKE-DONE >> poke.out
