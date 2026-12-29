"""codeteam: run any git repo as a team of standing sessions.

Setup
  codeteam init      MANIFEST (--lanes A,B | --all-lanes) [--dry-run]
  codeteam launch    MANIFEST [orc | staff | all | NAME ...] [--dry-run]
  codeteam status    MANIFEST
  codeteam trust     MANIFEST                  mark every launch folder trusted in ~/.claude.json
  codeteam codex-trust-copy MANIFEST APPROVAL_PROFILE [--install-path PATH]
                             copy the approved Codex hook trust into $CODEX_HOME/config.toml
  codeteam roles     MANIFEST                  re-render every role file
  codeteam repin     MANIFEST PIN [--ref REF]  move a pin branch to REF's tip
  codeteam sleep     MANIFEST NAME             clean, then stop one session (it goes dark)
  codeteam teardown  MANIFEST [--dry-run]

Talking
  codeteam say       MANIFEST CHANNEL FROM TYPE TO TEXT...
  codeteam watch     MANIFEST NAME             wait for new lines for NAME, print them, exit
  codeteam link-guides MANIFEST                make CLAUDE.md -> AGENTS.md in each finished lane
                     CHANNEL: general | a lane | an assistant | link:<team>

Features (a name chosen by the orchestrator; it travels with the work)
  codeteam unit      MANIFEST LANE FEATURE              worker worktree for FEATURE, off the lane
  codeteam squash    MANIFEST LANE FEATURE -m MESSAGE   worker -> lane
  codeteam push-up   MANIFEST LANE -f FEATURE -m MESSAGE  lane -> exchange (lab: -> base); refused if it
                             changes a path outside the lane's walls
  codeteam pull-down MANIFEST LANE [-f FEATURE]         exchange -> lane, or lane -> worker
  codeteam ready     MANIFEST NAME STEP FEATURE...      post READY for integrate or promote
  codeteam integrate MANIFEST -m MESSAGE FEATURE...     exchange -> integration
  codeteam publish   MANIFEST                           move main to candidate (v5.5); move nothing if main..candidate has an open security finding or the Backporter refuses
  codeteam discard   MANIFEST                           undo the last integrate
  codeteam approve   MANIFEST FEATURE                   tell the lanes FEATURE's worktrees can go
  codeteam retire    MANIFEST LANE FEATURE              remove an approved worker worktree
  codeteam backup    MANIFEST LANE [-f FEATURE]         push a lane or worker branch to the private mirror
  codeteam backup-sweep MANIFEST [--dry-run]            move verified backups from origin to the private mirror

Verifier run copies
  codeteam snapshot  MANIFEST LANE REF [--name NAME]  run copy at REF, on branch snap/<lane>/<name>
  codeteam drop      MANIFEST LANE NAME

Tools
  codeteam install-tool TOOL BUILD                 install a Code Chi tool build beside the current one on
                             this Mac and omega, smoke-test it and switch. Roll back on a failed smoke test.
                             Keep one previous build.

Planning
  codeteam preflight-lookup FILE... [-p WORKTREE]  symbols, callers, impact and covering tests of a planned
                             file set, from the codegraph CLI; records the plan; when the index is missing, stale
                             or unusable, or its answer is cut short, prints the rg fallback and a NOTE line
                             and exits 0; exits non-zero only when no plan is recorded
  codeteam plan-check MANIFEST WO                  compare the files v5.5 request folder WO changed with
                             preflight-lookup's recorded plan for it and with the zone's walls, and file a
                             finding per gap (no recorded plan, an unplanned file, or a file outside the
                             walls); exit 1 when there are any
  codeteam seat-files MANIFEST [SEAT ...]          the files each seat reads, by kind, as JSON (re-read:
                             role, rules, skills, commands; restart: agents, settings, mcp, and env,
                             which holds values: its launch flags, exports and --settings; hooks: none)

Memory
  codeteam decide    MANIFEST SUBJECT TEXT...      file a decision (TEXT ending in ? : a decision needed)
  codeteam decide    MANIFEST --list SUBJECT       the decisions filed for SUBJECT
  codeteam milestone MANIFEST TEXT...              file the team's milestone status
  codeteam milestone MANIFEST --read               the team's milestone status

Branches: one line. Every tier is cut from the tier above it.
  factory  base -> integration -> exchange -> lane/<lane> -> unit/<lane>/<feature>
  lab      base -> lane/<lane> -> unit/<lane>/<feature>
Work moves up one tier at a time, squashed and naming its feature. Updates
come down the same line by merge. When enabled, backups go to the private
mirror; the base is pushed by whoever ships it.
Every worktree is on a branch: codeteam makes no detached checkouts.

Layout (worktrees under ~/devlop):
  <worktree_root>/
    design/        <repo>-<base>/ (the base checkout, `repo`), <Session>/ledger, scratchpad
    integration/   <repo>-<base>-integration/, <Session>/ledger, scratchpad   (factory)
    exchange/      <repo>-integration-exchange/, <Session>/ledger, scratchpad (factory)
    workcrews/<Lane>/  <repo>-<parent>-<Lane>/, <repo>-<Lane>-<feature>/, ledger/, scratchpad/
    <pin>/         <repo>-<ref>-pin/ on branch pin/<team>, and a `current` link
    team/          general.log, sessions.json, roles/, launch/, claude/
  ~/.local/state/codeteam/team-links/   channels between team orchestrators
The orchestrator and the designer work in the base checkout and may work in
every tree below it. Worktree folders are named <REPO>-<PARENT>-<WORKTREE>.
Every scratchpad/ is excluded from Time Machine when it is created.

Functions marked LIFTED come from ddfactory's wormhole. Their comments
record bugs that were already paid for; keep them.
"""
from pathlib import Path

from dan.adapters.net import HttpNet
from dan.program.session import open_session, prepare_session_environment, runtime_ports
from dan.runtime.commands import Commands
from dan.team.install import DEFAULT_PATH


def codeteam(root: Path, argv: list[str]) -> None:
    args = Commands.parse(__doc__, argv, DEFAULT_PATH)
    prepare_session_environment(
        ssh=args.cmd not in {"status", "seat-files", "watch", "preflight-lookup", "plan-check", "decide", "milestone",
                             "codex-trust-copy"}
    )
    ports = runtime_ports(checkout=root)
    session = open_session(ports, __doc__)
    session.net = HttpNet()
    session.main(args)
