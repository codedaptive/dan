# 0099: What ccwuji init is given for each zone and each root file

Date: 2026-12-08. Written by Designer-CodeteamJJ, on Coord-land #26641 (milestone 7, part 2, the setup).

## What changed in the spec

§11, moving every team, step 4, under `ccwuji init`:
- **A zone's paths** are `zone_folder_paths` less the root files: the zone's owns, its owned tests, its deps' paths,
  its lane's `jin.toml`, and the `conftest.py` files above them. The files outside them that its tests load are not
  given to init. G4's run widens the zone folder by them for that run (`ccwuji folder widen`, §3).
- **A root file given as a glob** is passed as its matches in the repository, expanded as `missing_root_files`
  expands it.

## Why

- **Zone paths.** The step already said "its own paths and its deps'". This names the function that gives them.
  Under ccwuji, `zone_folder_paths` reads the disk and adds no loaded test files, since those come from a jj file
  list. A zone's config paths are its folder's lasting cone. §3 keeps a folder as narrow as its work needs and widens
  it for one run, so the loaded files belong to the run, not the config. G4 still sees every file a jj zone folder
  holds, because its run widens the folder by them.
- **Root-file globs.** Wuji's cone takes folders only. A path that names nothing in the tree goes to git as written
  (Wuji SPEC-folders WO-folders-1), so a glob would reach git literally. Its matches name real files. A top-level
  match is checked out in every folder anyway (cone mode), and a nested one brings its parent folder.

The freeze limit (creator #25410 (4)) holds: G4 runs on the same files as before.

## Later on 12-08: three edges (Coord-land #26696, from Kong's check of m7-setup-globs)

- **The lane's `jin.toml`** is among a zone's init paths on a ccjin team, as the step already listed it.
  `zone_folder_paths` adds it only when given `own`, so the setup passes the zone's owns for every zone but orc. Given
  `own`, orc would lose its whole-tree `.`.
- **Orc's `.`** stays. "Less the root files" takes out only an entry that is a root file or one of its matches.
- **A zone left with no path** is given none. Wuji's zone folder adds the root files to every zone's cone (SPEC-cli
  05), so that folder holds what a jj zone folder of root files held.
- Both `.` and an empty list are read by Wuji's `init` and cone as git reads them. The setup's real-binary rows must
  show that `ccwuji init` takes each and that `ccwuji folder zone` fills the folder as above. Any refusal is a Wuji
  gap for Orc-Mortar.
- **Wuji refuses both** (Coord-land #26699, on ccwuji 0.8.0): `ccwuji folder zone orc` refuses `.`, and `ccwuji init`
  refuses `--zone app=`. Both went to Orc-Mortar as Wuji gaps 10 and 11 (#26700), and §11 step 1 now lists them
  among what a ccwuji release must carry before the move. The spec's form stays. A codeteam-side workaround, such as
  listing every top-level folder for orc, would go stale whenever a top-level folder is added, because Wuji's zone
  paths are fixed at init.
