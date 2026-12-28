"""codeteam2: codeteam's runtime on herdr.

    codeteam2 up <manifest>                 the team's hc core, roles, the staff (one start at a time), the loop
    codeteam2 run <manifest> [--once]       the loop (normally in its own terminal in the team's hc session)
    codeteam2 say [--no-wake] <manifest> <channel> <sender> <TYPE> <to> <text...>
                                            send a message (v1's signature, so role files keep working);
                                            in a session (CODETEAM_SESSION) <sender> must be that
                                            session, or codeteam (tools); else an unknown CODETEAM_SESSION is refused;
                                            --no-wake starts no one: a sleeping session holds it until it runs
                                            (passed on to another team's say, link:<team> and a link to another
                                            team's assistant included; refused for this team's external assistants'
                                            channels and an assistant's own links)
    codeteam2 handoff <manifest> [--read [SEAT]]   write your handoff from stdin, or read a seat's (default: yours)
    codeteam2 decide <manifest> <subject> <text...> [--by WHO] [--scope repo|central]   record a decision, replacing the previous one on that subject
                                            a failed retire of the one it replaces prints `retire <fact_id>: <state>`
                                            (plus ` (<reason>)`); exit 1 when still active or unknown
    codeteam2 decisions <manifest> [words...] [--replaced] [--scope repo|central]   list matching decisions, optionally including replaced ones
    codeteam2 milestone-status <manifest> [text...] [--scope repo|central]   show or set the current milestone status
                                            a failed retire of the one it replaces prints `retire <fact_id>: <state>`
                                            (plus ` (<reason>)`); exit 1 when still active or unknown
    codeteam2 watch <manifest> <name> [--now]   messages for a session that are not delivered yet
    codeteam2 await <manifest> <lane> <feature>   record that the lane waits for a feature (v1's wait record);
                                            push-up of that feature sends the lane a NOTE
    codeteam2 launch <manifest> <name...>   start sessions now, one at a time (the loop also starts them for mail)
    codeteam2 sleep <manifest> <name>       end a session (/exit) when it is idle; one with background work is left running unless --force
                                            (one the loop restarted in the last 5 minutes is refused, even with --force)
    codeteam2 restart-when-safe <manifest> <name...|all>   mark sessions for a fresh restart: the loop ends each once it is idle
                                            with no queued mail and no background work, or at its first turn end an hour
                                            after the mark (all skips designers)
    codeteam2 status <manifest>             every session's real state and its mail
    codeteam2 lists <manifest> [--milestones]   the task lists' exception lines; --milestones adds the milestone summary
    codeteam2 tail <manifest>               follow the team's messages live
    codeteam2 compact-now <manifest> <name> [transcript]   /compact, then the resume line, when idle
    codeteam2 drop <manifest> <id...> [--note TEXT]   take messages out of the queue (kept on record): queued,
                                            held, or prompted and still awaiting their turn; says per id,
                                            exits 1 when any id was not dropped
    codeteam2 ensure-loop <manifest>        start the team's hc core and the loop if the team is up and they are not
                                            (run every minute by the team's per-user launchd agent)
    codeteam2 down <manifest> [--close]     end every session; --close then removes the team's finished terminals (a live one is named)

Everything else (unit, squash, push-up, integrate, promote, sweep, ...) is codeteam v1's.
"""

KIND = "logic"
