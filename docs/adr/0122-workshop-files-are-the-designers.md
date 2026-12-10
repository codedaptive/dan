# 0122: Workshop files are the designer's

- **Date:** 2026-12-10
- **Who decided:** Bob confirmed creator's split on decision 4 of the Dan charter gap list: "confirmed" (creator
  #30216). The designer wrote the line.
- **What changed in the spec:** SPEC v5.5 gains §23.
  - The manifest key `workshop_files` lists the workshop paths: on codeteam-jj, `docs/design/` and `docs/adr/`.
  - Only the designer writes them, in its orc request folders. The zone guard refuses every floor seat, the
    orchestrator included, and says the designer writes it.
  - The designer's commits reach the base unchanged in the orchestrator's squash.
  - The orchestrator's own files stay its `orchestrator_owns`: `teams/`, `scripts/`, root `tao.toml` and `jin.toml`,
    `README.md`, and the top-level integration and validation tests. Each zone's `jin.toml` stays with its lane.
- **Why:** The charter's "what it does" 4 makes any attempt by a floor agent to edit a workshop file fail with an
  error, and the floor builds to the spec; it does not change it. Until now the spec lived in orc's walls, which every
  orc session could write.
- **The designer's calls:**
  - **The paths.** The paths are `docs/design/` and `docs/adr/`, not `docs/spec/`: this repository keeps its specs in
    `docs/design/`. Every file there is a spec, a design note or a drawing.
  - **The rules files** live in the team's rules folder, outside the repository, so the key does not list them.
    Creator writes them with Bob's yes.
  - **A conflict for Bob.** The charter's "Words used here" also counts Code Chi Tao's rule file and Code Chi Jin's
    check file as workshop files. Bob's confirmed split gives the root `tao.toml` and `jin.toml` to the orchestrator.
    The spec follows the split. The charter's line is creator's to bring into line, or Bob's to settle.
