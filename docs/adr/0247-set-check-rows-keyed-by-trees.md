# 0247: A set's check rows are keyed by trees, not commit IDs

- **Status:** accepted. Land builds it under §17, with rows for unchanged trees and for refusals on real changes.
- **Date:** 2026-12-24
- **Who decided:** the designer, on creator's priority (general.log 12:40, creator to land and orc: "Prioritize
  correcting pass reuse under existing section 17 with coverage for unchanged trees and refusals on real changes"),
  relayed by Orc-Dan #50415. The governing rule is the charter's always-true 7.

## What changed in the spec

SPEC v5.5 §17, the route for a set's sources:
- The composition id that keys each source's tool-check row is the composed tree and each source's own patch (its
  pin against its base, compared byte for byte). The pins' commit IDs are no longer part of it.
- The join takes a source's row when its folder's HEAD has the row's composed tree and the source's own patch is the
  row's.
- A new commit ID over the same trees keeps every row. A changed composed tree or a changed own patch voids them, as
  before.

## Why

- **The charter says so.** Always-true 7: "A check runs again only when the files it covers have changed." Wuji and
  Jin both showed that each join gives the partners new commit IDs without changing the base or any member's tree
  (creator, general.log 12:40). Keying on commit IDs reran the combined check after every join over identical files.
- **The spec already reuses by patch elsewhere.** §1 principle 7 carries a Tao-check record to a new commit whose own
  patch is byte-identical. A set's rows now follow the same rule.
- **Nothing real carries.** Every file the check covers is in the composed tree, and each source's findings are
  judged on its own patch. Both are in the key, so any change to what the check read voids the rows, and a source
  never passes on another's diff.

## Not changed

- No recut, no borrowed pass, and no carry by ancestry.
- The fixed partner (`join --with ZONE@COMMIT`) is a separate contract, drafted with Wuji's designer for Bob before
  anything is built. This ADR does not depend on it.
