# 0096: Absorb is a landing-script step, the fold's form, and Wuji reads info/attributes

Date: 2026-12-08. Written by Designer-CodeteamJJ. Each part names who asked.

## What changed in the spec

- **§4 step 4, absorb** (Coord-runtime #26236, Orc-Codeteam-jj #26252, on creator #26232). The lead runs
  `codeteam-land <manifest> absorb <request>`. The step reads the request's start from its record (`zone_boundary`)
  and absorbs into the request's own commits after it, leaving a set member's partners out, as the join does. A
  hotfix's move of a folder (§22 step 5) records the start again.
  - Until the step is built, a lead runs `jj absorb --into '<zone_boundary>..@'` with the commit from its record,
    and the zone guard holds it to that range. Once the step is built, the guard refuses a lead's own `jj absorb`.
  - Under ccwuji, the lead still runs `ccwuji absorb` (§11, "What an agent runs"). Its range is the request's by
    construction (Wuji ADR 0049).
  - This replaces ADR 0095's plan of a lead-typed range held by the guard.
- **§5 step 2 and §9 step 3, the fold** (Coord-land #26239). The command is `codeteam-land <manifest> fold <zone>`,
  with `--wo <request>` for a request folder, as land builds it. A zone's fold refuses, exit 3, while a request folder
  is open on the commits it would rewrite. It runs under the zone's ZIT lock and its landing hold.
- **§11, moving every team, step 1** (Orc-Codeteam-jj #26258, from Kong's check via shared #26247). A ccwuji release
  must also read merge attributes from `$GIT_DIR/info/attributes` as git does, not only from the committed
  `.gitattributes`.

## Why

- **Absorb.** A range typed by the lead needs the lead to know a commit that only the record holds. Runtime found the
  record's `base` going stale after a rebase. Orc found that `cmd_join.py` re-records `zone_boundary` at every join,
  and that only a hotfix's move left it stale. A step that reads the record itself puts the range out of every
  caller's hands, as Wuji's own absorb does ("Here the range is the verb's own, so no caller can widen it", Wuji ADR
  0049). It keeps one command in the role words for jj, and the guard's check becomes "refuse" instead of "parse
  this exact range".
- **The fold's form.** It follows what land is building. It makes no difference to what the fold does.
- **Info attributes.** Land's install writes the `merge=union` rules for the changelogs, `CHANGELOG.md` and
  `*_CHANGELOG.md`, into `.git/info/attributes` (`union_logs.py`, `install_union_logs.py`), and jj and git honour them
  there. `DECISIONS.md` and `RULINGS.md` merge as plain text (corrected on 12-08 from Kong's check of okqoxrpl: this
  line first named `DECISIONS.md` too). Wuji read only the committed `.gitattributes`, so the first ccwuji landing to
  touch a changelog would conflict. Orc offered two ways:
  (a) Wuji reads the file git reads, or (b) the drain commits the rules into every team's `.gitattributes`. I took
  (a), as Orc recommended: Wuji then behaves as git does, and no team's tree changes. (b) stays in reserve if Wuji
  says no.

The freeze limit (creator #25410 (4)) holds. The absorb step narrows what a lead can absorb into, and the other two
change no check.
