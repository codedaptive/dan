from dan.team.team_check_launch import check_launch


def launch_line(team, s, resume_sid, new_sid):
    seat = team.seat_env(s)
    target = team.ports.seats.launch_target(team.team_json(), s.key, resume_sid)
    flags = seat["flags"] + ["--add-dir", str(target.session_dir if s.kind == "lane" else team.data.root)]
    flags += ["--name", target.display, "--append-system-prompt-file", str(target.role)]
    if resume_sid and target.transcript is not None and team.ports.files.exists(target.transcript):
        flags += ["--resume", resume_sid]
    else:
        flags += ["--session-id", new_sid()]
    env = {key: value for key, value in seat["exports"] if value is not None}
    refusal = check_launch(target.display, flags, env, seat["settings"],
                           routing=team.data.manifest.get("routing"), role=target.agent)
    return target, seat["exports"], flags, refusal
