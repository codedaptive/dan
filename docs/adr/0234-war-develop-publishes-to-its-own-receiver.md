# WAR 0234. develop-1.x publishes to its own guarded local receiver until Wuji's per-branch evidence rule lands

- Date: 2026-12-24.
- Asked by: creator #49318 ("Urgent hard-block WAR now ... Designer create WAR under Bob policy"), with Wuji #21704
  and #21728-29 (via creator) confirming the route is supported. Written by the designer under Bob's WAR form (Bob,
  through creator, #29027, 2026-12-19: a workaround is a WAR, not an ADR; it says what it works around and why, what
  could go wrong while it stays in, the proper fix and its owner, and the files that implement it; the ADR with the
  same number retires it). Director-Dan supports a disposable proof now, not a live cutover (09:02).
- Status: withdrawn unused, never in force on a live repository. Bob's direct decision (creator #49364, 2026-12-24)
  is that while Jin is off, the agents' passing Make tests stand as the proof: commit, land and push internally with
  no Jin result, with no new tool or code work, and no separate receiver. Creator owns the one live publication of
  18d7281f0 on the current origin. That is what SPEC v5.5 §11 already says (the publish rule names `g7-passed`
  on every team, and a team without ccjin records `g7-passed` once its G7 has passed), so the spec does not change.
  Creator's disposable proof (09:05) was the only use. Number 0234 stays taken, and no ADR 0234 follows.

## What it works around

The team's guarded local origin, `/Users/bob/devlop/team-codeteam-jj/design/codeteam-jj` (its reference-transaction
hook runs `ccwuji guard-hook`), judges every publish by one rule for the whole receiver: `publish` needs
`ccjin-proven` (Orc-Wuji, general.log 08:29). Wuji 1.3.2 applies that rule to `develop-1.x` as well as to `main`, and
has no rule per branch until 1.4.0.

Dan runs with `[land] jin = 0`. Under SPEC v5.5 §1 ("The key", `jin = 0`), every test runs through make, no step calls
ccjin or makes a receipt, and a green G7 records `g7-passed` and publishes. Dan's evidence is therefore the genuine
combined Make pass: on tested integration 18d7281f0 it is 12/12. The receiver refuses G8's atomic publish of
18d7281f0, and `develop-1.x` and `main` both stay at 882ec008d.

These routes are refused:
- **Relabelling the pass `ccjin-proven`.** That would be synthetic evidence, against §1 and the Make-only test rule.
- **Adding `|combined-pass` to the shared rule.** That would loosen `main` too.
- **A guard bypass or a manual push.**

## The workaround

`develop-1.x` gets its own guarded local receiver. That receiver's rule accepts `combined-pass` for `develop-1.x`
alone. It is seeded from the origin's `develop-1.x` at 882ec008d. While this WAR stands, the new receiver is
`develop-1.x`'s one authoritative home, for reads and writes together. A switch of pushes alone would leave every
reader on a stale `develop-1.x` (Wuji #21728-29).

It holds only while all five of the following hold:

1. **One authoritative `develop-1.x` (the lease).**
   - The new receiver holds the lease from the moment routing switches.
   - While it does, nothing writes `develop-1.x` on the original origin, which stays at 882ec008d.
   - Every reader and writer of `develop-1.x` goes to the new receiver:
     - the landing tool's publish (Nagatha);
     - `dan-1x`'s fetches and the zone moves after a publish (Orc-Dan);
     - the Backporter;
     - the docs seat's base reads;
     - the backup and mirror runs;
     - every other team that reads Dan's develop.
2. **`main` is out of reach.**
   - The new receiver holds no `main` and no `candidate` ref, and its guard refuses creating either.
   - On the original origin, `main`, `candidate`, their rules and their refs are unchanged.
   - `main` still moves only there, by §12's `promote` and `publish`, with its refusals.
3. **Genuine evidence, exactly.**
   - What publishes is 18d7281f0 itself, with its existing approvals and its real 12/12 combined-pass record.
   - Nothing is relabelled, rebuilt or re-approved.
   - The new receiver's guard runs on every update, with no bypass.
4. **History and visibility.**
   - The seed carries every ref that other teams and tools read: the heads, and the refs the original hides from
     receive-pack (`refs/landed`, `refs/backup`, `refs/archive`, `refs/wuji/replayed` and `refs/jj`).
   - Each publish's records stay readable by every team reader, the evidence and approvals included.
5. **Proven on a disposable copy first** (the proof, below), before any live routing changes.

The stable backport keeps moving on its own. The Backporter cuts `main`'s internal commit from the `develop-1.x` it
reads on the new receiver, under §12's refusals, and moves `main` on the original origin under its unchanged rule.

## The proof (creator, on a disposable copy)

On copies of the original origin and of `dan-1x`, with the new receiver set up as for live use:

- The guarded publish 882ec008d to 18d7281f0, with the original approvals and the 12/12 combined-pass, is accepted by
  the new receiver.
- On the new receiver, an update that creates `main` or `candidate` is refused.
- The copy of the original origin refuses the same publish, as today. Its `main` and `candidate` are unchanged, and
  so are its evidence rule and its refs.
- The new receiver's ref list, after seeding and after the publish, holds every ref of the original's that other
  teams read (Orc-Dan checks it against its list).
- Each `develop-1.x` reader in the copy reads 18d7281f0 from the new receiver, and none reads the original's
  `develop-1.x`.

The first verified result is reported to creator, Director-Dan and Orc-Dan before any live switch.

## What could go wrong while it stays in

- **A reader left on the original** sees `develop-1.x` at 882ec008d, a stale base for cuts, backports and other teams'
  reads.
- **A writer left on the original** forks `develop-1.x` into two lines. The lease and the routing list exist to stop
  that, and the switchback checks it.
- **Evidence and approvals recorded only on the new receiver** are lost at the switchback unless they are carried
  across exactly.
- **The backup and mirror** go stale for `develop-1.x` if they still read the original.
- **A misconfigured guard on the new receiver** could accept `main`. The proof's refusal check guards against it.
- **Two homes for one branch** confuse anyone who reads the original by habit. While the WAR stands, the original's
  `develop-1.x` is not authoritative.

## The proper fix, and its owner

Wuji's evidence rule per branch, promised for Wuji 1.4.0, lets one receiver require `combined-pass` for `develop-1.x`
while `main` keeps its own rule unchanged. Wuji owns building it, and creator owns setting it on the original origin.
When it lands, ADR 0234 records the switchback and retires this WAR.

## The switchback (retirement), in order

1. **The rule is ready.** Wuji's rule per branch ships, and creator sets the original origin's `develop-1.x` rule to
   accept `combined-pass`, leaving `main`'s untouched. This is proven first on a disposable copy.
2. **Freeze.** No publish runs: Nagatha holds the landing. Read the new receiver's `develop-1.x` tip T and its records.
3. **Transfer.** Publish T onto the original origin by the supported guarded publish, a fast-forward from 882ec008d.
   It carries T's approvals and evidence exactly, along with every history and backup ref made since the seed.
4. **Verify.** All of these must hold on the original origin:
   - `develop-1.x` is T;
   - its ref list holds the new receiver's;
   - the evidence and approval records are present;
   - `main` and `candidate` are unchanged.
5. **Restore routing.** Every reader and writer goes back to the original origin, and the lease is released.
6. **Keep the new receiver.** It is kept read-only, not deleted: no deletion is authorised. It goes only when Bob says.
7. **Record it.** ADR 0234 records the switchback, and this WAR is retired.

## The files that implement it

- **The original origin, unchanged:**
  - `/Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/.git/config`, including its `receive.hiderefs` lines;
  - `.git/hooks/reference-transaction`;
  - `.git/wuji/guard.json`;
  - its Wuji evidence rule.
- **The new receiver:**
  - a bare repository whose path creator names, for example beside `/Users/bob/devlop/.repos/dan-2x-origin.git`;
  - its `hooks/reference-transaction` (`ccwuji guard-hook`);
  - its Wuji guard and evidence config: `develop-1.x` needs `combined-pass`, and no `main` or `candidate` ref is
    allowed.
- **Routing:**
  - `/Users/bob/devlop/dan-1x/.git/config`, for `develop-1.x` fetch and push;
  - the configuration of each other `develop-1.x` reader that creator lists in the proof: the Backporter's
    checkout, the integration checkout, the backup and mirror runs, and any other team's reader.
- **Dan's repository:** no code change. If the route needs a repository file, Orc-Dan carries it in an orc request
  with this WAR's retirement line. Examples are a manifest key or a root file naming the receiver. No test may pin the
  new receiver as correct behaviour.
