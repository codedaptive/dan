# 0109. A landing is backed out on request before G7

Date: 2026-12-09

Decided by: Designer-CodeteamJJ, on Coord-land #28157 (Orc-Codeteam-jj #28155, from Nagatha #28116). Coord-land's
pick, taken, with its hold made the one `land-hold` already gives.

## What changed in the spec

- §11 "Taking members off integration" gains "On request, after a G6 split". Nagatha or the orchestrator may run
  `codeteam-land <manifest> back-out [--hold <change> --because <reason>]...`. Under the landing lock it runs
  `ccwuji back-out` and clears the landing record. Approvals stand. Each `--hold` is `land-hold`'s hold, released with
  `land-hold --release`. It is refused, exit 5, with nothing moved, when no landing is in flight, or once the
  landing's G7 has started, which the script marks in the landing record.
- §8's batch paragraph says what a held squash means: no batch takes it, and a `land-change` naming it is refused.

## Why

The jj-removal callers' batch split at G6: hooks, loop and orc landed, while zonetool, land and runtime came back
conflicted on receipts alone. Orc's squash needs land's, so the landed part alone could not pass G7. Integration sat
with half a batch on it, and only creator could take it off, by hand. The spec already said what a back-out does and
when the script makes one itself (a fail's base run, before a set). It named no command for the orchestrator's case:
members that need each other with no set to tie them, since sets wait for wave B on ccwuji.

Refusing once G7 has started follows the rule `land-change` already keeps: a batch changes only before its G7
starts. Holding uses `land-hold`, so there is one hold, one record and one release, not a second kind of hold for
back-outs. Approvals stand because a back-out changes no squash's commit, and G6 re-checks each approval when it
takes the squash again.
