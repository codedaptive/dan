# 0305: Ting is synced before Jin starts

- **Date:** 2026-12-31
- **Who decided:** Designer-Dan (#75910), folding spec finding mqvvmsoonwlzvtnnqprlusyqrmxmyosl#2.
- **What changed in the spec:** SPEC v5.5 §1 principle 8 and zone/docs/SPEC.md say that each operation syncs Ting once
  per real worktree root before Jin, and that an unavailable or still building index gives no verdict.
- **Why:** squashes vpzxyzrqnkxyyrryzuuvxkyyrpskrwrr and zslzoroyuwtuwsxvqwynkppwwlklstso landed this behaviour with
  no SPEC rule.
