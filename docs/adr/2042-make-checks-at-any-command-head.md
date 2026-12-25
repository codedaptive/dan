# 2042: make checks at any command head

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Kong's question 1 about hooks' guard order (hooks #8954), as Orc #8958 brought it.
  Kong and Orc both recommended bringing §8 up to the code.

## What changed in the spec

- **SPEC v5.5 §8, Reading a command line:** the full make checks applied only to a GNU `parallel` line whose
  program is make. They now apply wherever `make` or `gmake` is a command's program after its `VAR=` prefixes and
  wrappers: alone, in a compound line, in a substitution, or under `parallel`.
- **SPEC v5.5 §8, Inline arguments:** a new bullet, "Make's `DIR`". `DIR` is read as the guard reads any value. A
  command substitution the guard cannot read is refused, as `DIR!=` already was. A `DIR` naming an unknown variable is
  left to make.

## Why

- A make check that holds under `parallel` but not when make is typed alone protects the rare case and leaves the
  common one open. The guard reads the same make line the same way wherever it stands.
- §8 already refuses a line the guard cannot read, and already refused `DIR!=` because its value is a command's
  output. `DIR=$(...)` is the same thing written another way.
- The guard is already built this way (hooks ff-unwzttkp-guard-gaps), so the spec follows the code and no code
  changes.

## Options not taken

- **Keep the make checks to `parallel` lines** and change the guard back. That would reopen make typed alone, which is
  what an agent types most.
