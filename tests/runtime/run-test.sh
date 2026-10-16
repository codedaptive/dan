#!/bin/bash
set -u
RT=$HOME/zb/bin/codeteam-rt; cd $HOME/rt; rm -rf A B D registry.json*
export CODETEAM_REGISTRY=$HOME/rt/registry.json CT_TMUX_SOCKET=ctest CT_COMPACT_HOURS=0.001 CT_EXIT_HOURS=0.002 CT_EXIT_WAIT=3 CT_KILL_WAIT=3
tmux -L ctest kill-server 2>/dev/null; tmux -L ctest new-session -d -s ct -n base
./launch-fake A 0 >/dev/null; ./launch-fake B 1 >/dev/null
(cd B/swt && sleep 100000 | STUBBORN=1 python3 $HOME/rt/claude-fake B $HOME/rt/B/decoy.jsonl >/dev/null 2>&1 &)
sleep 0.5; DECOY=$(ps -eo pid,args | awk '/claude-fake B .*decoy/ && !/awk/ {print $1}')
echo "== E watcher"; mkdir -p W/inbox W/outbox; (sleep 1; echo hi > W/inbox/m1.md) & $RT watch W/inbox --timeout 5 --interval 0.2; echo hi > W/outbox/m1.md; $RT watch W/inbox --timeout 1 --interval 0.2
echo "== A1 tick at ~4s idle: expect /compact for A and B"; sleep 4; $RT tick | sed 's/^[^ ]* //'
sleep 1; echo "A typed: $(tr '\n' ' ' < A/A.typed)"
echo "== A2 tick: expect compaction confirmed"; $RT tick | sed 's/^[^ ]* //'
echo "== A3 tick at ~8s: A /exit -> asleep + clean; B stubborn -> idle check"; sleep 3; $RT tick | sed 's/^[^ ]* //'
echo "A cleaned: $(wc -l < A/swt/cleaned 2>/dev/null || echo 0)"; IC=$(ls B/mail/inbox | grep _idle); echo "B idle-check file: $IC"
echo "== C1 B answers busy"; echo busy > B/mail/outbox/$IC; mv B/mail/inbox/$IC B/mail/done/; $RT tick | sed 's/^[^ ]* //'
echo "== C2 B idle again, no answer -> precise kill"; sleep 8; $RT tick | sed 's/^[^ ]* //'; IC2=$(ls B/mail/inbox | grep _idle); echo "second check: $IC2"; sleep 0.5; $RT tick | sed 's/^[^ ]* //'
echo "decoy $DECOY alive: $(kill -0 $DECOY 2>/dev/null && echo yes || echo NO)"
echo "== D pid reuse: register D with decoy pid but other cwd"; mkdir -p D/swt D/mail; $RT register D --pid $DECOY --cwd D/swt --mail D/mail --target tmux:ct:none --launch true >/dev/null
python3 - <<'P'
import json,os; p=os.environ["CODETEAM_REGISTRY"]; d=json.load(open(p)); d["sessions"]["D"]["pending_exit"]="_idle-check-x.md"; json.dump(d,open(p,"w"))
P
$RT tick | sed 's/^[^ ]* //'; echo "decoy alive after refused kill: $(kill -0 $DECOY 2>/dev/null && echo yes || echo NO)"
echo "== B wake: mail for asleep A"; $RT send A/mail task1 "do it" >/dev/null; $RT wake | sed 's/^[^ ]* //'; sleep 1; echo "A warmed: $(wc -l < A/swt/warmed)"
echo "== F nudge: A awake, mail waiting, no watcher"; $RT wake | sed 's/^[^ ]* //'; sleep 0.5; echo "A typed: $(tail -1 A/A.typed)"
echo "== status"; $RT status
kill $DECOY 2>/dev/null; tmux -L ctest kill-server
