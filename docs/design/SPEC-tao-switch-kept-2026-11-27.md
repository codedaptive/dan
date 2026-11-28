# codeteam-jj's switch to Code Chi Tao: what the leftover search keeps (2026-11-27)

Temperare is renamed Code Chi Tao, the program `cctao`, with the rule file `tao.toml` (team tao's SPEC-rename,
`team-tao/design/Designer-Tao/ledger/reports/SPEC-rename.md`). That spec's section "For codeteam-jj's held switch"
leaves codeteam-jj's side to codeteam-jj; set tao-program (land, runtime, deck, shared, zonetool) is that side. This
file is the kept list that SPEC-rename's own list covers only for team tao's repository.

## The search
SPEC-rename's two searches, run by each lead over its walls before its squash and by Orc over the repository before
the set publishes: `git grep -n -i -P '(?<![-\w])(tm|temperare)(?![-\w])'`, and `git grep -n -E
'"tm[-.]|tm-ci|tm-accept'`. Every hit is in the list below or is fixed. Kong reads the kept hits against this list. It
is a search, not a check anyone adds.

## What is kept, and why
1. **Moot's rule-file path, `tools/temperare/tao.toml`**, in `zone/tests/integration/test_land_v55_tool_check_command.py`
   (:47, :104, :106). It is the real path of moot's rule file (`teams/moot.toml` `check_rules`), so the test names a
   path that exists. The folder is moot's; the string changes when moot moves its file, not before.
2. **`tm` meaning something other than the tool:**
   - Time Machine: `share/codeteam_tm.py` and what tests it (`tests/integration/tm-exclusions.py`, its name, its
     local `tm` and its `"tm-exclusions-seed-"` folder prefix; the `tm-pieces` case id in
     `tests/unit/test_codeteam_program_modules.py`); `tm.log`, the stub tmutil's log, in `zone/tests/buildq-sched.sh`.
   - A local team variable: `tm` in `tests/integration/land-reach-declared.py` and `land-reach-narrow.py`.
3. **"Temperare" naming the team as it was** (SPEC-rename kept 3): the team's old manifest, folders and session names
   (`teams/temperare.toml`, `team-temperare`, `Orc-Temperare`) where a test fixture or a dated record names them. The
   team is now tao (`teams/tao.toml`); live code and manifests name it so.
4. **Dated records:** entries in a `CHANGELOG.md` (`zone/docs/CHANGELOG.md:49`), reports under `docs/reports/`, ledgers
   and message logs. They record what was.
5. **Bob's quoted words:** the ruling quoted in `SPEC-deck-savings-2026-11-20.md` ("ts, tm and mr …", #6583).
6. **This file**, which must name what it keeps.

## Not kept
- Every other `tm` or `temperare` that names the tool, its folder or its messages is renamed in its own lane's member
  of the set, under one name: `cctao`, `tao.toml`, `~/.local/state/cctao/`. No second name, no fallback (SPEC-rename,
  "Not chosen").
- Findings recorded before the switch keep `Temperare` as their `by`; nothing reads the old name, and the first `cctao`
  tool-check writes one new row per finding still open from Temperare (Kong sev 2 on tao-program-land, accepted by
  Orc-Codeteam-jj #20178). Rewriting the old rows is not chosen.
