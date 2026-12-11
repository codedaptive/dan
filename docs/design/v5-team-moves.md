# Moving each team to branch flow v5 (2026-11-06)

From `codeteam-land <manifest> migrate plan` on each real repo (read-only). Every team: halt landings, `migrate check`
(green full suite on exchange's tip), `adopt`, `lanes`, `requests`, `reverts`, `retire`, then `[land] enabled = true`,
`install-hook`, `alpha-install`, `service install`, re-render roles, restart the loop. Lab teams skip check and adopt.

| Team | Kind | Exchange vs integration | Must be on exchange before adopt | Lanes with unpushed work | Work in progress | Full-suite tier | Special |
|---|---|---|---|---|---|---|---|
| moot | factory | 2,055 ahead | 1 (0eb7c92aff CHANGELOG) | 9 of 40 | 122 requests (20 dirty) | alphallm | suite running now on dff63cc659 |
| tessera | factory | 338 ahead | none | 3 of 7 (resolve, store, tools) | 57 requests (9 dirty) | local | mid-restructure (workspace split); lanes held |
| codegraph | factory | 254 ahead | 2 (incl. 12086bae docs) | 0 of 5 | 12 requests | local | halted |
| codeteam | factory | 214 ahead | none | 0 of 7 | 2 requests (1 dirty) | local | its repo is the harness: `allow_committers = ["codeteam"]` so the builder's direct commits to main stand |
| forge | factory | 13 ahead | none | 0 of 5 | none | local | halted |
| fulcrum | factory | even | none | 0 of 9 | none | local | the real fulcrum repo: Bob's go before anything is run on it |
| aimodel | lab | (base is integration) | n/a | 1 of 4 (training) | 6 requests + v1 unit worktrees | local | running |
| bench | lab | (base is integration) | n/a | 0 of 3 | none | local | halted |

## moot, on its move day (Bob, 2026-11-07)

After `enabled = true`, codeteam lands one `orc` work order in moot: `scripts/push-checks.py` drops checks a, e and h
(replaced by the docs pass and the API delta) and runs b, c and d over the changed files only; the published-docs and
agent-memory checks run once, in the landing gate, not again in `.githooks/pre-commit` and `check-gates.sh`. Then
`[land] gates` lists only the scoped b, c, d.
