#!/bin/bash
RT=$HOME/zb/bin/codeteam-rt; cd $HOME/rt; rm -rf A B registry.json*
export CODETEAM_REGISTRY=$HOME/rt/registry.json CT_TMUX_SOCKET=ctest CT_COMPACT_HOURS=0.002 CT_EXIT_HOURS=0.006 CT_EXIT_WAIT=3 CT_KILL_WAIT=3
tmux -L ctest kill-server 2>/dev/null; tmux -L ctest new-session -d -s ct -n base
./launch-fake A 0 >/dev/null; ./launch-fake B 1 >/dev/null
echo "== t=0 tick: nothing"; $RT tick | sed 's/^[^ ]* //'
echo "== t=8 tick: /compact both"; sleep 8; $RT tick | sed 's/^[^ ]* //'; sleep 0.5
echo "== t=9 tick: confirmed"; $RT tick | sed 's/^[^ ]* //'
echo "== t=10 tick: nothing new (already compacted this idle stretch)"; $RT tick | sed 's/^[^ ]* //'
echo "== activity on A resets idle"; $RT send A/mail job "x" >/dev/null; echo ok > A/mail/outbox/job.md; mv A/mail/inbox/job.md A/mail/done/; $RT status | head -1
echo "== t=23 tick: A /compact again (new idle stretch? no: idle 13s<exit), B -> exit -> idle check"; sleep 13; $RT tick | sed 's/^[^ ]* //'
IC=$(ls B/mail/inbox | grep _idle); echo busy > B/mail/outbox/$IC; mv B/mail/inbox/$IC B/mail/done/
echo "== B answered busy"; $RT tick | sed 's/^[^ ]* //'; $RT status
tmux -L ctest kill-server
