host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def put_to_sleep(name, e, how):
    host.make_target(e.get("swt"), "clean")
    e.update(state="asleep", asleep_since=host.stamp(), slept_by=how, pending_exit=None, pid=None, birth=None)
    host.log(f"{name}: asleep ({how})")
