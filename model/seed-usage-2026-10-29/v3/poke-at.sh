# One-time timed poke (Bob, 10-26 01:5x: "check again at 4am"; the app scheduler was denied).
# Sleeps until the given HH:MM, then: rescan + sweep status (run-poke.sh), sweep --apply, commit roster/routing.
# Log: poke-at.log. Usage: bash poke-at.sh 04:00
cd "$(dirname "$0")"
T="${1:-04:00}"
now=$(date +%s); tgt=$(date -j -f "%Y-%m-%d %H:%M" "$(date +%Y-%m-%d) $T" +%s)
[ "$tgt" -le "$now" ] && tgt=$((tgt + 86400))
echo "poke-at: sleeping until $(date -r $tgt) (pid $$)" > poke-at.log
sleep $((tgt - now))
echo "start $(date)" >> poke-at.log
bash run-poke.sh >> poke-at.log 2>&1
grep -q POKE-DONE poke.out && echo "poke ok" >> poke-at.log || { echo "POKE FAILED" >> poke-at.log; exit 1; }
python3 -I sweep.py --apply > apply.out 2>&1; echo APPLY-DONE >> apply.out
grep "APPLIED\|rror\|complete" apply.out >> poke-at.log
(cd ~/devlop/team-moot/team/claude/agents && grep -H "^model:\|^effort:" request-lead.md preflight-checker.md test-runner.md port-mapper.md) >> poke-at.log
cp poke.out reqtree.out apply.out ~/devlop/codeteam/scratchpad/usage/v3/
SW=$(grep -q "^APPLIED" apply.out && python3 -I -c "import csv; r=[x for x in csv.DictReader(open('slices.csv')) if x['note'].startswith('sweep ') and not x['end']]; m=max(x['start'] for x in r); print('; '.join(x['note'][6:] for x in r if x['start']==m))")
if [ -n "$SW" ]; then
  (cd ~/dev_docs/simple-machines-docs && git add shared/agent_catalog/roster.md shared/agent_catalog/routing.csv && git commit -q -m "sweep $(date +%m-%d\ %H:%M) (timed poke): $SW" && git log -1 --format='commit %h %s') >> poke-at.log 2>&1
fi
echo "POKE-AT-DONE $(date)" >> poke-at.log
