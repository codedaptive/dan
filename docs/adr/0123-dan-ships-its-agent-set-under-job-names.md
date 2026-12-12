# 0123: Dan ships its agent set, under job names

- **Date:** 2026-12-10
- **Who decided:** Bob, answering creator #30493: "ship the agents scrubbed and they get generic personas no kong no
  nagatha etc." (creator #30499). Creator checked the designer's plan, with the name mapping, and approved it as
  written (#30506). The designer wrote the line.
- **What changed in the spec:** SPEC v5.5 gains §24.
  - The repository holds `agents-bundle/`, built from the agent catalog by `scripts/export-agents`, with
    `mapping.toml` and `manifest.json`.
  - Every seat and agent is named for its job.
  - The manifest's `[seats]` table names the seats and replaces `orc_name` and `guard`. Every seat name is read
    through one function.
  - The bundle is scrubbed, and the export fails on any hit from the Publisher's private-terms list.
  - `init` installs the bundle when a manifest has no `claude_source`.
- **Why:** A blind review found Dan's README asked readers to adopt a whole operating model with no self-contained
  setup. Checking it, the designer found that `init` sets a team up anywhere, but its agents cannot start without the
  agent and rule files, which lived only in our private catalog. Bob's rule for the review: where a README promises
  more than the code does, the code is fixed. The persona names and our private details belong to our teams, not to
  the product.
- **The mapping:**

  | Persona | Seat or agent | Shipped name |
  |---|---|---|
  | Orc-<team> (Skippy) | repo-orchestrator | Orchestrator |
  | Designer-<team> (Skippy) | repo-designer | Designer |
  | Kong | spec-guard, spec-guard-check | Reviewer |
  | Nagatha | integration-builder | Lander |
  | Backporter | (outside the catalog) | Publisher |
  | Coord-<zone> (Simms) | zone-coordinator | Coordinator-<zone> |
  | Perkins | security-reviewer | Security reviewer |
  | Bilby | request-lead | Lead |
  | Smythe | preflight-checker | Preflight checker |
  | Frey | test-writer | Test writer |
  | Bilby-submind | port-coder, mechanical-coder | Coder, Mechanical coder |
  | Reed | test-runner | Test runner |
  | Adams | change-reviewer | Change reviewer |
  | Adams-comments | comment-integrity | Comment checker |
  | Kinsta | root-cause-investigator | Investigator |
  | Nagatha-submind | test-scout, test-mover | Test scout, Test mover |
  | Newton, Smythe-map, Friedlander, Nert, Scorandum | math-expert, port-mapper, voices only | not shipped |

- **The designer's calls:**
  - **Change reviewer** keeps its qualifier, because Reviewer is the seat that approves squashes.
  - **A `coordinator` key** sits beside creator's six `[seats]` keys. Coordinators are named `<coordinator>-<zone>`,
    so our teams keep `Coord-<zone>` and a new team gets `Coordinator-<zone>`.
  - **MOOT is named; its internals are not.** Bob barred MOOT internals, not MOOT. MOOT is public, and the charter's
    "what it does" 7 makes Dan work with it. So the memory skill, seat-resume and start-clean ship (Orc-Dan #30538).
    They call MOOT "the memory plugin" and name its tools only by their full names. The skill ships as `memory`.
    The private-terms list bars both `moot` and `mootx01`, and only the full tool names pass (Backporter #30554). The private-terms list is not loosened: a first answer to allow `moot` in the bundle was withdrawn,
    because the list has no per-path scope and the edit would have loosened the gate for the whole tree
    (Backporter #30547).
  - **The scrub, made plain after the first export's review** (Orc-Dan #30601):
    - Shipped text cites no spec section, ADR, message or work order, because a stranger cannot follow one.
    - "The quiet machine" ships as "the validation machine".
    - The public Code Chi tools and MOOT may be named.
    - MOOT internals follow creator's split (#30572): private editions and repositories, estate ids, ports and vault
      paths. How a seat uses MOOT's public tools ships.
    - A file's source in `manifest.json` is its catalog path.
    - spec-guard and spec-guard-check both ship as Reviewer: one job, run as a session and by the lead.
  - **Creator becomes the team's owner** in shipped text. Creator is our setup seat, and a stranger's team has none
    (Orc-Dan #30538).
  - **`orc_name` and `guard` are read no more,** rather than kept beside `[seats]`. Creator sets `[seats]` on every
    running team before the defaults change, so no fallback is needed.
- **Corrected 2026-12-12** (Orc-Dan #32691, runtime #32689).
  - §24 step 1 had named "fold" as a third review mode. `review` has two values, as §7 step 3 and the catalog's
    `review_mode` say: unset, which sends back, and `"fix-forward"`.
  - The catalog's `-fold` roles (`request-lead-fold`, `preflight-checker-fold`, `zone-coordinator-fold`) are a lane
    trial in which the leads map the change themselves. No `review` value picks them, and no live manifest sets
    `review = "fold"`.
  - So §24 step 1 now names the two values, and says any other value is read as unset. That matches §7 step 3,
    where unset sends back.
  - Runtime's bundle-fixes had mapped "fold" to fix-forward, which is now a value the spec does not have.
- **Clarified 2026-12-12** (Orc-Dan #33047, land #33046). No decision changed.
  - Kong read §24.3's `lander` key as the integrator test and called land's use of §8 a severity-1 boundary break.
  - §8 already sets who may land and publish: the assistant whose agent is `integration-builder`. §24.2 maps the
    lander seat to that agent, so the two name one seat.
  - §24.3 now says a `[seats]` name is for mail and naming only, and §8 holds where they differ. It also says the
    Backporter is the `publisher` seat, and that creator, being outside the team, has no key.
- **Clarified 2026-12-12** (Coord-hooks #33076). No decision changed.
  - §24.3's table gains the `docs` key, default `"Docs"`, which §26 step 2 already named and the shared
    `seat_name` already had.
  - §23.2 says the `[seats]` designer name only addresses the designer. The zone guard's test stays the assistant
    whose role is `designer`, as with §8's integrator.
  - §26 step 6 says the same of the docs seat (Coord-hooks #33079): the guard's test is the assistant whose agent is
    `docs`, and the `[seats]` docs name only addresses it.
- **Clarified 2026-12-12** (runtime #33148, Orc-Dan #33151). No decision changed.
  - §24.3's old-keys line had left out `builder`, the key moot, forge and fulcrum use to name the integrator. Runtime's
    seat-name-switch retires it with `orc_name` and `guard`. The line now names all three and the `[seats]` key that
    replaces each.
