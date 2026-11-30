"""codeteam-slot's tool runner: run_tool.py is the entry codeteam-slot execs for a gated call with a slot job file. It
runs the tool as its child, passing signals on (forward_signals), records the tool's exit in the job file and ends
the way the tool did (exit_like_tool). A gated xcodebuild runs under watch_build, which copies its output through and
ends it when it is silent and idle past the silence limit; xcodebuild_watch.py is the watch's entry for a call with
no job file."""
