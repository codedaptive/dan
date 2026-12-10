# 0120: A proven receipt answers even under --fresh, and a broken one answers no verdict

- **Date:** 2026-12-10
- **Who decided:** Bob, on decision 3 of the Dan charter gap list ("agree", via creator #30157). The charter's
  always-true 7 now reads "A check runs again only when the files it covers have changed, or when its last run
  failed". Orc-Codeteam-jj #30163 recommended the line; the designer wrote it.
- **What changed in the spec:**
  - SPEC v5.5 §6 step 2:
    - `zit <zone> --fresh` now runs fresh only the selected checks whose last receipt is not `proven`, a counted
      `flaky` included.
    - A `proven` receipt answers even under `--fresh`.
  - §6 step 2 and §8 step 3 rule 2: a receipt that records `broken` (ccjin's record of a machine fault, from 0.5.4)
    answers no verdict, as a `failed` one does.
- **Why:** `--fresh` reran every check G4 selects, `proven` ones whose files had not changed among them. That is the
  rerun always-true 7 rules out. The machine fault `--fresh` was made for (moot, 12-10: a full disk) leaves a
  `failed` or `broken` receipt, never a `proven` one. So limiting `--fresh` to receipts that are not `proven` keeps
  what it was for. A `broken` receipt says the run did not finish on the code, so it cannot answer a verdict.
