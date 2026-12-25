"""The deck's sources read into one snapshot dict: collect() and the Cache its callers keep.

The deck only reads: nothing here writes a file. Nothing here takes, tests or releases a flock (the build queue runner's lock
included) or runs any git command. It runs one targeted `lsof` per `ps` run for the tool pids, if any,
plus the terminals port's list and the disk_free_gib port (osascript) for the free space of the volume holding the
home folder, reusing any list or volume job still in flight from an earlier pass. Each build queue is read from
its job files, queue.toml, queue-runner.json and restart/stages records; each team's landing from land's record
files. Every reader returns None, an empty value or "?" when its source fails, so one broken source never stops a
refresh. The snapshot is plain JSON
(str paths, epoch floats, ints, bools, None). The entry point is dan.deck.collect.snapshot.collect.
"""

KIND = "logic"
