# 2037: completion runs `make clean`, and `make tingclean` is a separate target

- **Status:** accepted
- **Date:** 2026-12-24
- **Who decided:** Bob, through creator #6198 and #6200: "At completion run make clean always, then separately make
  tingclean ... make clean never invokes tingclean, directly or indirectly." The designer put it into the spec on
  zonetool #6531 and Orc-Dan2x #6533. Creator #6498 then suspended every automatic Ting deletion.

## What changed in the spec

- **SPEC v5.5 §28 step 1.** The clean command is `make clean`. `zone/zone.mk` defines it when the repository has no
  root Makefile of its own. A repository that has one keeps its own `clean`, and `zone.mk` adds none. `make
  zone-clean` stays as Dan's own name for the same removal. The earlier line "Dan adds no `clean` alias" is gone.
- **SPEC v5.5 §28 step 1, `make tingclean`.** A separate target removes only the checkout's disposable Ting files.
  Neither target calls the other. While creator #6498's suspension holds, nothing automatic calls `tingclean`.
- **SPEC v5.5 §28 step 2.** Join, landing and retirement run `make clean` before the folder is removed. A failing
  clean keeps the folder and is reported.
- **SPEC-build-output-clean §1** (shared #6733, Orc #6735). A seat runs `make clean` in a finished folder before it
  disposes of it, which is Bob's order to the lanes. The completion clean follows §28 steps 1 and 2, and the idle
  clean and the zone folders' clean stay `make zone-clean`.

## Why

- **Bob's order is newer and names the commands.** The "no `clean` alias" line was the designer's call, carried over
  from Dan 1.x, and was not Bob's words. His 2026-12-24 order names `make clean` and `make tingclean` and says how they
  relate.
- **The clash it guarded against is avoided.** `zone.mk` defines `clean` only when the repository has no root
  Makefile, so a repository's own `clean` always wins. Bob's 2026-12-23 order already treated that target as the clean
  command.

## Option not taken

- **Ask Bob first.** Not needed: his order is explicit, and it overrides only the designer's own earlier call.
