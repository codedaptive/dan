# 2026: external assistants are seats for handoff, not for launch or sending mail

- **Status:** accepted. Runtime's team-external-seats (`Team.seats()`, fc11848d9) builds it, together with shared's
  external-seats (`SeatData.seats`, e60368b8a) and loop's read of `data.seats`. Fixes xyopzkpt#3.
- **Date:** 2026-12-24
- **Who decided:** the designer, on Kong's check of set xyopzkpt#3 (loop #5284, Orc-Dan2x #5287; Coord-shared
  #5281), following the handoff-guard-owners decision behind herdr-core §10.8.3 "Every seat counts".

## What changed in the spec

herdr-core §10.8.3, under "Every seat counts":
- there are two seat lists. `staff` is the orc plus the managed assistants, and launch, teardown and init use it.
  `seats` is the orc plus every assistant in manifest order, external ones included. Handoff, the `decide` and
  `milestone-status` verbs (to find the caller's seat) and the hook's team read it (loop #5488). `dan.model.team.SeatData` carries both, and runtime's `Team.seats()` gives `seats`;
- an external seat sends no `codeteam2 say` under its own session: a `CODETEAM_SESSION` naming one is refused,
  as it was before. Mail to an external seat is delivered as before.

## Why

- **Handoff needs every seat.** §10.8.3 makes an external assistant a seat of its team, so a `team` role must be able
  to find its handoff and the guard must know whose file it is. With only `staff`, externals were invisible to both.
- **Launch must not see them.** The loop never starts or stops an external seat; its session runs elsewhere. So
  `staff` stays as it was, and every launch, teardown and init caller is unchanged.
- **Sending stays refused because nothing needs it.** No team has an external seat today (v2 decision 64: "There are
  none left"). The sender check reads the managed sessions, and widening it would let a name the loop never started
  send as a seat, with nothing to gain until a team adds an external seat that must send. That team brings the case,
  and it is decided then.

## Options not taken

- **One list, with externals in `staff`.** Every launch and teardown caller would need its own external filter, and a
  missed one would start or stop a session the loop does not own.
- **Let an external seat send through `seats`.** It widens who may send as a seat, with no seat that needs it.
