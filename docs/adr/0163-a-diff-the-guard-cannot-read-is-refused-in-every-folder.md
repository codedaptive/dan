# 0163: a diff the guard cannot read is refused in every folder

- **Status:** accepted, not built. Hooks builds it as a fix-forward after squash qwtzwkvr (ff-lruykysn-2d).
- **Date:** 2026-12-17
- **Who decided:** the designer, from the documents (the charter's "what it does" 4, SPEC v5.5 §23 step 2),
  answering Coord-hooks #35563 (#35567). This replaces the folder scope of ADR 0161.

## What changed in the spec
- **SPEC v5.5 §23 step 2, "A diff the guard cannot read".** Diff input to `patch` or `git apply` that the guard cannot
  read is refused to every seat but the designer, in every folder:
  - every folder of the team's repository, whether or not `workshop_files` is set;
  - a folder the guard cannot know;
  - a folder outside the repository.
- **Removed:** the line "A folder outside the repository is not refused", and the limit of zone folders to teams that
  set `workshop_files`.
- **Added:** a diff saved to a file first is one the guard can read, and is judged by the files it names.
- **Unchanged:** the lanes' existing refusal of pipes and process substitution inside the repository and the lane
  copies (hooks #35563, item 2).

## Why
- ADR 0161 left folders outside the repository open. Its reason was that no protected file can be written there.
  That is false.
- **A diff's own names choose the files it writes, not the folder it is applied in.**
  - On 2026-12-17, the designer ran this Mac's `patch` (`patch 2.0-12u11-Apple`) with `-p0` from an unrelated folder.
  - It wrote both a file named by an absolute path and a file named `../target/g.txt`.
  - `git apply` has `--unsafe-paths` for the same purpose.
- **So the guard cannot tell which files a diff it cannot read will write, from any folder.**
  - From a folder outside the repository, an absolute name reaches a request folder's `SPEC` file or a workshop file.
  - So does a `../` name from a zone folder of a team without `workshop_files`.
- **The charter's "what it does" 4 requires the refusal.** It says any attempt by a floor agent to edit a workshop
  file fails with an error.
- **The cost is one step.** A seat saves the diff to a file and applies it from there. The guard reads that diff and
  judges the files it names.
