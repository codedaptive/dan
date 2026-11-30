"""The build queue's code: runner/ (bin/codeteam-buildq), watchdog/ (bin/codeteam-watchdog), xcode/
(bin/swift-test-xcode), slot/ (the tool runner that bin/codeteam-slot execs, with the xcodebuild watch), kill_tree.py
(the process-tree kill of runner/ and slot/) and exit_fields.py (the exit and exit reason a settled job records). Each
command in bin/ is a thin entry that puts bin/ on sys.path (and share/, for the runner, the watchdog and the slot
watch, whose code imports share/ modules) and imports its part."""
