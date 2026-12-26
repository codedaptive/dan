# 0260: A finished folder runs make clean, then make tingclean, separately

- **Status:** accepted. zone/zone.mk's `clean: zone-clean` is on develop-1.x, and zonetool's separate `tingclean`
  target landed in qwyutrylkomqmnwosqxmnlyyutxulluq. Land's completion step remains pending.
- **Date:** 2026-12-25
- **Who decided:** Bob, 2026-12-24, through creator (general.log:30947, :30950, :30959). The designer folds it on
  Orc-Dan's decision needed dan hooks-solmypzs-design (3545c38d), from Kong's solmypzs#35 and #37 and Director-Dan
  #53030.

## What changed in the spec

- **SPEC v5.5 §29 step 1:**
  - `zone/zone.mk` gives `make clean` as `make zone-clean` for a repository with no `clean` of its own. This
    replaces "Dan adds no `clean` alias".
  - `make tingclean` is a separate target. It closes the finished checkout's own index handles, then removes only
    that checkout's disposable Ting files. It never calls the clean, and the clean never calls it.
  - At completion, before removal, the clean runs and then `tingclean`, each recorded. The lane runs both by hand
    until land's completion step does.
- **SPEC-build-output-clean §1.2** gains the completion clean as a second exception beside §29's gate. The zone
  guard allows a lane those targets only in its own worktrees.

## Why

- **Bob ordered it, after the older rule.** On 12-24 at 13:01 he said: "Immediately direct all lanes to run make
  clean after work finishes, before checkout disposal". At 13:02 he corrected it: "KEEP TARGETS INDEPENDENT. make
  clean never invokes tingclean ... At completion run make clean always, then separately make tingclean". The
  11-28 line "a lane never runs a clean target for disk's sake" is about cleaning in the middle of work, and it
  stays. Bob's later order adds one clean, in the lane's own finished folder.
- **Kong's #35 read the old line alone.** The guard's `clean` for lanes (guard-allows-own-clean, check_make.py:21)
  carries out Bob's order. It is not a breach. The spec simply had not caught up.
- **No per-zone list is needed (#37).** `make zone-clean` works only under its own resolved zone or request root
  and refuses on any doubt (§29 step 1). The guard allows `make` only in the lane's own worktrees. A make pointed at
  another folder is the real gap, and that is #39 (`make -f ../X/Makefile`), which hooks is already fixing.

## Options not taken

- **Ask Bob which rule wins.** Both are his, and the later one names lanes and the completion step outright. The
  two do not conflict once the old rule is read as covering the middle of work, which is the only case it
  addresses.
- **List `clean` per zone in zone/zone-targets.json** (#37). It would duplicate a scope that the target already
  enforces.
