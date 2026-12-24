# 2035: a decision with a line break or a delimiter in a field is refused

- **Status:** accepted. Shared builds the check in the decision type (`dan.model`), in decide-field-refusal.
- **Date:** 2026-12-24
- **Who decided:** the designer, on Orc #6048. Director #6044 found the fault and Orc confirmed it at 1abc6245b.

## What changed in the spec

- **herdr-core §10.4, "A decision line stays readable".**
  - `decide` refuses a decision, before any store is touched, when any of its fields holds a line break, or when its
    subject, date or who holds ` | `. The refusal names the field.
  - The check lives in the decision type, so both adapters refuse alike and the contract suite holds one behaviour.
  - A store that already holds a bad line is repaired by hand. Code never rewrites it.
  - The line format and the records already written are unchanged.

## Why

- **One bad write broke every later read.** A decision line is one line with fields split by ` | `. A text holding a
  newline, or a subject holding ` | `, was written as given. Parsing then rejected that line, and every later
  `decisions` read and `decide` on the same store failed.
- **Refusing at entry costs the least.** It stops the fault where it starts, says plainly what to change, and leaves
  the line format and the existing data alone.

## Options not taken

- **Escape or quote the fields.** That changes the line format, so every reader and every record already written would
  have to move with it.
- **Skip unreadable lines when reading.** A decision would vanish without anyone being told, and the store would hold
  lines nobody can read.
