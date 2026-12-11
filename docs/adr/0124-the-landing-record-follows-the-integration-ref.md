# 0124: The landing record follows the integration ref

- **Date:** 2026-12-11
- **Who decided:** Kong's pick and shared's recommendation, brought by Orc-Dan (#30605, from shared #30597). The
  designer wrote the line, as a spec gap the documents left open.
- **What changed in the spec:** SPEC v5.5 §8 step 1 gains "The record follows the ref". On a ccwuji team,
  `ccwuji land` can move integration and then refuse (folder-not-moved). Its error now says moved, did not move, or
  unknown, and the landing record follows the ref:
  - **Moved:** the squash stays a member.
  - **Did not move:** it leaves the record.
  - **Unknown:** the script reads the ref.
  G7 waits until the integration folder is on the ref.
- **Why:** §8 did not say what the record does when the ref and the folder disagree. A record that drops a squash
  the ref holds would publish work that no record names. A record that keeps a squash the ref lacks would name work
  that never landed.
- **The designer's call:** G7 waits for the folder to reach the ref. G7 runs in the folder, and without this it
  would test a tree other than the one that publishes.
