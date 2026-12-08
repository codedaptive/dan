# 0091: What an agent runs on a ccwuji team

- **Date:** 2026-12-07
- **Who decided:** the designer, from the documents below. Coord-hooks raised it while building the ccwuji zone guard
  (#26064), and Orc-Codeteam-jj asked for the spec line (#26065). Kong recommended writing both points into §11.
- **What changed in the spec:**
  - SPEC v5.5 §11, "A team whose history is `ccwuji`", new bullet "What an agent runs":
    - the verbs an agent runs are `ccwuji save`, `absorb` and `resolve`, plus the reads `ccwuji status`, `ccwuji log`,
      `git diff` and `git log`;
    - a read takes `--actor`;
    - every verb that writes is the landing script's, `join` included;
    - the zone guard refuses those to agents, and refuses `--actor` on any verb that writes.
  - SPEC v5.5 §11 step 5: the jj wrapper's refusal also names `ccwuji absorb` for `jj absorb`.
- **Why:**
  - **The same set as under jj.** The v5.5 agent files give a lead diff, log, status, commit, absorb and resolve. The
    zone guard judges exactly those (hooks `zone_guard/check_jj.py`). Every other jj verb runs through the seat's
    commands. On ccwuji the set keeps the same scope under the new names, so no agent gains or loses work.
  - **The join stays the landing script's.** Wuji SPEC-cli 01 lists `join` as an agent verb, but that is Wuji's
    general list. codeteam's Stage 2 wraps every join:
    - G3 waits for the ZIT lock;
    - G1 runs again when the request moved (§5 steps 1 and 2).
    A bare `ccwuji join` would skip both.
  - **`--actor` is refused only where it writes.** On a verb that writes, `--actor` names who acted, and an agent
    could record itself as `codeteam-land`. On `ccwuji log` it only filters what is shown, so refusing it there
    protects nothing.
  - **The freeze limit holds** (creator #25410 (4)). Nothing here lets work through with fewer checks, and no agent
    gets more latitude than under jj.
- **Not chosen:**
  - **Wuji's own agent-verb list.** It would let a lead join outside G3 and G1.
  - **Refusing `--actor` everywhere.** It blocks a harmless filter.
