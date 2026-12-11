# 0112. A request folder given up is dropped, with its tip kept

Date: 2026-12-09

Decided by: creator #28913 (from Orc-Wuji #28910, earlier creator #27676 (3)), marked not required, ordered by
Orc-Codeteam-jj #28916 as land's folder-remove-carried. Written into the spec by Designer-CodeteamJJ on Coord-land
#29274. Land's pick is taken, as built.

## What changed in the spec

SPEC v5.5 §5 step 4: on a ccwuji team, a request folder given up whose work never joined is removed with
`codeteam-land <manifest> folder-remove <wo> --drop --reason <why>`. That runs `ccwuji folder remove <path> --drop`,
which keeps the branch's tip under `refs/wuji/dropped/` (Wuji ADR 0071), and the reason goes into the retired record.
Without `--drop`, such a folder is refused, as before.

## Why

Wuji refuses to remove a request folder whose branch the zone does not contain, so that no work is lost. Some folders
are given up all the same. Two examples: a folder whose commits were carried into a fresh folder after a publish
rewrote the zone (Coord-land #27653), and Wuji's own seven parked folders. Creator removed those by hand, keeping a
backup ref. Wuji added `--drop` to keep the tip itself (Wuji ADR 0071, Orc-Wuji #28910), and agents are refused it as a harness verb, so the
landing script needs the option.

## Does it need Bob?

No. product.md gives creator a team's setup and tools, and asks Bob's go-ahead only for a change to a stage, a gate,
a lane cut or a check rule. This option changes none of them. Nor does it lose work, which rule 1 forbids: the tip
stays under `refs/wuji/dropped/` and the reason is recorded. It replaces a removal creator made by hand.
