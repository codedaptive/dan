from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def put_to_sleep(t, team, n, e, how):
    if n in team["lanes"] and t.sleep_clean and not team["lanes"][n].get("ref"):
        r = host.subprocess.run(t.sleep_clean, shell=True, cwd=host.lane_wt(t, n, team["lanes"][n]),
                           capture_output=True, text=True, env=host._git_env())
        host.say_line(f"{n}: `{t.sleep_clean}` exit {r.returncode}")
    e.update(state="asleep", pid=None, birth=None, pending_exit=None, asleep_since=host.time.time(), slept_by=how)
    host.say_line(f"{n}: asleep ({how})")
