# 0137: the ccwuji floor is 0.9.4, and a zone Wuji pauses after a publish

- **Status:** accepted, not built. The code is shared's ccwuji-floor-094 (93a6a3d46 and d9959eaf0) and wuji-094-pause,
  and land's paused-replay-files. None is on main yet; the docs seat marks this built when it lands (SPEC v5.5 §26
  step 4).
- **Date:** 2026-12-11
- **Who decided:** Shared raised the floor (#31233). Kong found the spec still naming 0.9.3 (via shared #31485 and
  Orc-Dan #31488). The designer wrote what was built into the spec.
- **What changed in the spec:** SPEC v5.5:
  - **§17, "The floor".** `CCWUJI_MIN_VERSION` is 0.9.4, and 0.9.3 is refused.
  - **§9 step 3, "A zone Wuji paused", new.** A replay that conflicts pauses the zone in its folder. Shared gives it to
    the landing script as conflicted. The coordinator gets one REQUEST naming the paused replay, the files and the
    folder. The zone's squash, rework, fold and join exit 2 while it is paused. Each pass leaves the zone as it is
    until the pause is resolved.
  - **§11, "A conflict only on receipt files".** A move after a publish whose conflicts are receipts only pauses the
    zone. The coordinator settles each receipt with `ccwuji resolve` in the zone folder, taking the base's version.
    This replaces the text that said Wuji 0.9.3 would settle them.
- **Why:** the spec named a floor the code no longer accepts. A paused zone was a case no line of the spec covered,
  so each lane wrote a `Chose:` line for it, and this records them.
