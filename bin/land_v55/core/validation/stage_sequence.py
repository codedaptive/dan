# stage_sequence: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its own file though only stage_admit uses it: buildq_dir and restart_lock sit between them in load order.
_stage_sequence = count()
