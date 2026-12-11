from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_sleep(t: Team, args):
    """Clean a session's worktree, then stop the session. It goes dark;
    `launch` resumes it later where it left off."""
    team = host.load_team(t)
    sessions = host.load_json(t.sessions_file, {})
    n = args.name
    if n != "orc" and n not in team["lanes"] and n not in t.assistants:
        host.sys.exit(f"unknown session '{n}'")
    if not t.managed(n):
        host.sys.exit(f"{n} is external; codeteam leaves its session alone")
    sid = sessions.get(n, {}).get("id", "")
    held = host.waiting_for(t, n)
    if held and not args.force:
        first = held[0]
        host.sys.exit(f"{n} has {len(held)} message(s) waiting, first from {first.get('from')} "
                 f"({first.get('type')}): not sleeping. Read them with "
                 f"`{t.cmd('watch')} {n} --now`. (--force sleeps anyway.)")
    if n in team["lanes"] and t.sleep_clean and not team["lanes"][n].get("ref"):
        wt = host.lane_wt(t, n, team["lanes"][n])
        r = host.subprocess.run(t.sleep_clean, shell=True, cwd=wt, capture_output=True, text=True,
                           env=host._git_env())
        host.say_line(f"{n}: `{t.sleep_clean}` " + ("done" if r.returncode == 0 else
                 f"failed ({r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}"))
    e = host.load_json(host.registry_file(t), {}).get(n)
    if e and e.get("pid") and host._rt().alive(e["pid"]):
        with host.registry_txn(t) as reg:
            gone = host._rt().precise_kill(n, reg[n])
            if gone:
                reg[n].update(state="asleep", pid=None, birth=None, asleep_since=host.time.time(), slept_by="sleep")
        host.say_line(f"{n}: dark" if gone else f"{n}: STILL RUNNING (see registry)")
    elif sid and host.session_live(sid):
        host.say_line(f"{n}: running but not in the registry; stop it by hand (no pattern kill)")
    elif host.os.environ.get("CODETEAM_SESSION") == n:
        # A lane in auto mode cannot see its own process, so it cannot stop
        # itself. Its build output is cleaned; the orchestrator stops it.
        ch = t.lane_channel(n) if n in team["lanes"] else (
            t.assistant_channel(n) if n in t.assistants else t.general)
        host.post(t, ch, n, "NOTE", t.orc_name(), f"ready to sleep: run `{t.cmd('sleep')} {n}`")
        host.say_line(f"{n}: cleaned; asked {t.orc_name()} to stop this session")
    else:
        host.say_line(f"{n}: already dark")
