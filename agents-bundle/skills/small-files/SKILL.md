---
name: small-files
description: The fleet's small-code-files rule in working form - one public symbol per file, 150 lines, named after the symbol, sibling tests, where a function lives, and how it applies to existing big files. Preloaded by orchestrators, leads, coders, test writers and reviewers.
---

# Small code files

A file an agent can read and understand in one pass. Applies to all code you write, in any language.

1. **One public symbol per file:** one public function, type, class, protocol or trait, plus private helpers nothing
   else uses. A type's extensions or impl blocks each get their own file.
2. **Named after the symbol,** in the language's own style: `open_database.rs`, `EventEnvelope.swift` and
   `EventEnvelope+Codable.swift`, `open_database.py`, `openDatabase.ts`. Folders follow the module path.
3. **At most 150 lines,** comments included; a test file holds more lines of tests than of setup. A file allowed past the limit says why in its
   header comment. The lead judges the objective, not the count.
4. **Tests:** the tests for the files of one folder share that folder's one setup file (the loader, the fakes, the
   fixtures: `conftest.py`, or `support.py` beside the tests). A test file holds tests only. A new source file's
   tests join the test file of the module it belongs to; a new test file is made when that one would pass 300
   lines. Tests of pieces working together go in their own files, against the public surface.
5. **Where a function lives:** the lowest level that covers all its callers (inside the kit, shared by the product,
   shared by the platform). When a second caller elsewhere needs it, it moves up a level; it is never copied. A move
   into another zone or into shared code is a request to that zone's owner.
6. **Identical behaviour is centralized; similar functions stay separate** until they converge.

## Existing files over the limit

It is never a reason to stop, wait or open extra work:

- New code goes in a new file that follows the rules above. Don't add a new function or type to a file already over
  150 lines; put it in its own file and call it from there.
- A work order that is already rewriting most of an over-limit file splits it as part of that work.
- Don't split old files on your own initiative or because of a review finding: that is hours of work spent on a mistake. The one other way old files get split is a conversion order the orchestrator plans for a zone on the designer's or the owner's direction. A conversion changes no behaviour and no public names or import paths, keeps every test passing, and moves each file's tests with it.
- Vendored or upstream code stays as its authors wrote it.

A reviewer lists a breach in new or changed code with the file and the rule number; the lead fixes it in the same
round. It is never a FAIL and never sends work back. A big file that was already big before this change is not
listed at all.
