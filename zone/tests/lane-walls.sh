#!/bin/bash
# zone/tests/lane-walls.sh: share/lane_walls.py, the ownership rule the zone guard, push-up and landing share
# (R-3, S-7, S-8). Table cases in one inline python run with /opt/homebrew/bin/python3, each reported by name:
# the constants and the frozen Walls; refused_by for zoned, walled and '.' lanes (areas, owns, case folding,
# reference docs, lockfiles, orchestrator_owns, lane_shared); owns_doc, lockfile, orchestrator_owned, walled() and others();
# load_walls (fallbacks, zone-docs.json, stripping, team.json, the manifest); an import that reads nothing.
# No git, no network. The only files are in a mktemp dir that is removed on exit.
root="$(cd "$(dirname "$0")/../.." && pwd)"
py=/opt/homebrew/bin/python3
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# -I: the environment and this script's folder are not on the path. -B: no bytecode is written into share/.
"$py" -I -B - "$root" "$tmp" <<'PY'
import dataclasses
import json
import os
import pathlib
import subprocess
import sys

root, tmp = sys.argv[1], pathlib.Path(sys.argv[2])
share = os.path.join(root, "share")
sys.path.insert(0, share)

import lane_walls as lw

ORC = "orchestrator"   # the owner the contract names when no lane owns a refused path


def W(**kw):
    return lw.Walls(**kw)


def refused(rel, w):
    return lw.refused_by(rel, w)


def load(**kw):
    return lw.load_walls(**kw)


# A copy of the shape of team/team.json: cli and zone are whole-repo lanes ('.') with owns;
# v2 and the model lanes are zones. A fixture, so the test does not move with the live file.
TEAM = {
    "cli": {"path": ".", "owns": ["bin/codeteam", "roles", "tests", "docs", "README.md", "MANUAL-zones.md"]},
    "zone": {"path": ".", "owns": ["zone", "share", "bin/zone-tool", "bin/cargo"]},
    "v2": {"path": "v2", "owns": []},
    "model-benchmarks": {"path": "model/benchmarks", "owns": []},
    "model-reporting": {"path": "model/reporting", "owns": []},
}
ZONE_OWNS = tuple(TEAM["zone"]["owns"])
CLI_OWNS = tuple(TEAM["cli"]["owns"])
DOCS = {"AKit": {"path": "packages/kits/AKit", "owns": []},
        "BKit": {"path": "packages/kits/BKit", "owns": []}}
KIT = {"kit": {"path": "packages/kit", "owns": ["share/*.py", "bin/zone-tool"]},
       "other": {"path": "packages/other", "owns": []}}
MOOT = {"mootx01": {"path": "apps/mootx01", "owns": []},
        "Mootx01-App": {"path": "apps/Mootx01-App", "owns": []}}
INST = {"mootx01": {"path": "apps/mootx01", "owns": []},
        "installer": {"path": "packages/installer", "owns": []}}
SAME = {"zone": {"path": ".", "owns": ["bin/codeteam"]},
        "cli": {"path": ".", "owns": ["bin/codeteam"]}}
SOLO = {"solo": {"path": ".", "owns": []}, "other": {"path": ".", "owns": []}}
OTH = {"zone": {"path": ".", "owns": ["zone", "share"]},
       "cli": {"path": ".", "owns": ["bin/codeteam", "roles"]},
       "v2": {"path": "v2", "owns": ["tools/v2-cli"]},
       "model-benchmarks": {"path": "model/benchmarks", "owns": []}}
BARE = {"zone": {"path": "zone", "owns": []}}

EMPTY = tmp / "empty-home"
EMPTY.mkdir()
HOME = tmp / "home"
(HOME / "zone").mkdir(parents=True)
(HOME / "zone" / "zone-docs.json").write_text(
    json.dumps({"_doc": "apps/mootx01", "INSTALLER": "apps/mootx01"}))
TEAMF = tmp / "team.json"
TEAMF.write_text(json.dumps({"lanes": TEAM}))
INSTF = tmp / "inst-team.json"
INSTF.write_text(json.dumps({"lanes": INST}))
BAD = tmp / "bad.json"
BAD.write_text("{not json")
NOLANES = tmp / "nolanes.json"
NOLANES.write_text(json.dumps({"product": "codeteam"}))
MISSING = tmp / "missing.json"


def ZL():   # team.json's zone lane: whole-repo, walled by cli and v2
    return W(lane="zone", zone=".", owns=ZONE_OWNS, lanes=TEAM, zone_docs={})


def V2():   # a zoned lane
    return W(lane="v2", zone="v2", owns=(), lanes=TEAM, zone_docs={})


def KITW():
    return W(lane="kit", zone="packages/kit", owns=("share/*.py", "bin/zone-tool"), lanes=KIT, zone_docs={})


def AK():
    return W(lane="AKit", zone="packages/kits/AKit", owns=(), lanes=DOCS, zone_docs={})


def MX():
    return W(lane="mootx01", zone="apps/mootx01", owns=(), lanes=MOOT, zone_docs={})


def MA():
    return W(lane="Mootx01-App", zone="apps/Mootx01-App", owns=(), lanes=MOOT, zone_docs={})


def teamw():
    return load(lane="zone", zone=".", owns=list(ZONE_OWNS), team_json=TEAMF, codeteam_home=EMPTY)


def fallback(team_json):
    w = load(lane="AKit", zone="packages/kits/AKit", owns=[], team_json=team_json, codeteam_home=EMPTY)
    return (w.others(), w.walled(), w.owns_doc("docs/reference/AKIT_SPEC.md"),
            w.owns_doc("docs/reference/BKIT_SPEC.md"), refused("packages/kits/AKit/x.py", w))


PASS = FAIL = 0


def check(name, want, thunk):
    global PASS, FAIL
    try:
        got = thunk()
    except Exception as e:
        got = f"raised {type(e).__name__}: {e}"
    if got == want:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name} (got {str(got)[:160]}, wanted {str(want)[:160]})")


# ---- tests/run.sh's walls table: case folding, lockfiles and ownership order
RUNSH = {
    "AKit": {"path": "kits/AKit", "owns": []},
    "BKit": {"path": "kits/BKit", "owns": []},
    "tooling": {"path": ".", "owns": ["README", "bench"]},
    "bench": {"path": "bench", "owns": []},
}
RUNSH_DOCS = {"INSTALLER": "apps/mootx01"}


def runsh_akit():
    return W(lane="AKit", zone="kits/AKit", owns=(), lanes=RUNSH, zone_docs=RUNSH_DOCS)


def runsh_tooling():
    return W(lane="tooling", zone=".", owns=("README", "bench"), lanes=RUNSH, zone_docs=RUNSH_DOCS)


for name, path, walls, expected in [
    ("AKit ownership order", "bench/h", runsh_akit, (True, "tooling")),
    ("tooling ownership order", "bench/h", runsh_tooling, (True, "bench")),
    ("tooling mixed case", "Bench/h", runsh_tooling, (True, "bench")),
    ("tooling lockfile", "kits/BKit/Cargo.lock", runsh_tooling, (False, None)),
]:
    check(f"runsh {name}", expected, lambda: ((owner := refused(path, walls())) is not None, owner))

# ---- the module's constants and its data type
check("ORCHESTRATOR is 'orchestrator'", ORC, lambda: lw.ORCHESTRATOR)
check("LOCKFILES are Cargo.lock and Package.resolved", {"Cargo.lock", "Package.resolved"},
      lambda: set(lw.LOCKFILES))
check("OWNED_DOC_DIRS are docs/reference, docs/_public/reference and docs/internal/reference",
      ("docs/reference", "docs/_public/reference", "docs/internal/reference"),
      lambda: tuple(lw.OWNED_DOC_DIRS))


def frozen():
    w = W(lane="v2", zone="v2", owns=(), lanes=TEAM, zone_docs={})
    try:
        w.lane = "x"
        immutable = False
    except dataclasses.FrozenInstanceError:
        immutable = True
    return (immutable, tuple(f.name for f in dataclasses.fields(w)))


check("Walls is a frozen dataclass: lane, zone, owns, lanes, zone_docs, orchestrator_owns, lane_shared",
      (True, ("lane", "zone", "owns", "lanes", "zone_docs", "orchestrator_owns", "lane_shared")), frozen)
check("Walls.orchestrator_owns defaults to () (a Walls built without it, as before)", (),
      lambda: W(lane="v2", zone="v2", owns=(), lanes=TEAM, zone_docs={}).orchestrator_owns)
check("Walls.lane_shared defaults to ()", (),
      lambda: W(lane="v2", zone="v2", owns=(), lanes=TEAM, zone_docs={}).lane_shared)

# ---- a zoned lane (v2 in team.json)
for name, path, walls, owner in [
    ("zoned in area", "v2/codeteam2.py", V2, None),
    ("zoned other area", "model/benchmarks/x.py", V2, "model-benchmarks"),
    ("zoned owned folder", "docs/ROADMAP.md", V2, "cli"),
    ("zoned unowned", "nobody/x.txt", V2, ORC),
    ("zoned mixed case", "V2/x", V2, "v2"),
    ("owns glob", "share/a.py", KITW, None),
    ("outside glob", "share/a.txt", KITW, ORC),
    ("owns folder", "bin/zone-tool/sub/x.sh", KITW, None),
    ("owns mixed case", "BIN/zone-tool", KITW, "kit"),
]:
    check(name, owner, lambda: refused(path, walls()))
check("zoned: the zone folder itself is in the lane's area", True, lambda: V2().in_area("v2"))
check("zoned: v2x/y is a sibling folder, not the zone; no owner, so orchestrator",
      (False, ORC), lambda: (V2().in_area("v2x/y"), refused("v2x/y", V2())))

# Reference docs: own, another zone's, outside the folders, unclaimed, and the longest stem.
for name, walls, path, expected in [
    ("own SPEC", AK, "docs/reference/AKIT_SPEC.md", True),
    ("own INTERFACE", AK, "docs/_public/reference/AKit_INTERFACE.md", True),
    ("other SPEC", AK, "docs/reference/BKIT_SPEC.md", False),
    ("outside", AK, "docs/other/AKIT_SPEC.md", False),
    ("nested", AK, "docs/reference/old/AKIT_SPEC.md", False),
    ("short stem", MX, "docs/reference/MOOTX01_APP_SPEC.md", False),
    ("long stem", MA, "docs/reference/MOOTX01_APP_SPEC.md", True),
]:
    check(f"owns_doc {name}", expected, lambda: walls().owns_doc(path))
for name, walls, path, expected in [
    ("own SPEC", AK, "docs/reference/AKIT_SPEC.md", None),
    ("own INTERFACE", AK, "docs/_public/reference/AKit_INTERFACE.md", None),
    ("other SPEC", AK, "docs/reference/BKIT_SPEC.md", "BKit"),
    ("other INTERFACE", AK, "docs/_public/reference/BKit_INTERFACE.md", "BKit"),
    ("outside", AK, "docs/other/AKIT_SPEC.md", ORC),
    ("unclaimed", AK, "docs/reference/NOBODY_SPEC.md", ORC),
    ("long stem", MX, "docs/reference/MOOTX01_APP_SPEC.md", "Mootx01-App"),
]:
    check(f"refused doc {name}", expected, lambda: refused(path, walls()))

# Lockfile decisions through both public interfaces.
for path, expected in [("v2/sub/Cargo.lock", None), ("Cargo.lock", None),
                       ("model/benchmarks/Package.resolved", None), ("Cargo.lock.bak", ORC)]:
    check(f"refused lockfile {path}", expected, lambda: refused(path, V2()))
for path, expected in [("Cargo.lock", True), ("model/benchmarks/Package.resolved", True),
                       ("Cargo.lock.bak", False), ("v2/x.rs", False)]:
    check(f"Walls.lockfile {path}", expected, lambda: V2().lockfile(path))

# ---- a walled lane (zone '.' with other lanes' areas)
for name, path, owner in [
    ("walled other area", "v2/x", "v2"),
    ("walled mixed case", "V2/x", "v2"),
    ("walled sibling folder", "v2x/y", None),
    ("walled unowned", "lib/unowned.rs", None),
    ("walled owned file", "bin/codeteam", "cli"),
]:
    check(name, owner, lambda: refused(path, ZL()))
check("walled: zone lane may edit bin/zone-tool", (True, None),
      lambda: (ZL().in_area("bin/zone-tool"), refused("bin/zone-tool", ZL())))
check("walled: a walled lane's own owns do not matter (cli may edit bin/codeteam it owns)", None,
      lambda: refused("bin/codeteam", W(lane="cli", zone=".", owns=CLI_OWNS, lanes=TEAM, zone_docs={})))
check("walled: the owner is never the lane itself (zone and cli both list bin/codeteam), owner cli",
      "cli", lambda: refused("bin/codeteam", W(lane="zone", zone=".", owns=("bin/codeteam",),
                                               lanes=SAME, zone_docs={})))
check("walled(): true for zone '.' when another lane has an area", True, lambda: ZL().walled())
check("walled(): false for a zoned lane", False, lambda: V2().walled())


def solo():
    return W(lane="solo", zone=".", owns=(), lanes=SOLO, zone_docs={})


check("'.' lane with no other lane's area: not walled, others() empty, may edit every path",
      (False, [], None, None), lambda: (solo().walled(), solo().others(), refused("v2/x", solo()),
                                        refused("bin/codeteam", solo())))
check("others(): other lanes' zone paths and owns, not its own and not '.'",
      sorted([("cli", "bin/codeteam"), ("cli", "roles"), ("model-benchmarks", "model/benchmarks"),
              ("v2", "tools/v2-cli"), ("v2", "v2")]),
      lambda: sorted(tuple(x) for x in W(lane="zone", zone=".", owns=("zone", "share"),
                                         lanes=OTH, zone_docs={}).others()))
check("zoned lane names itself on a case-only match: Zone/x from lane zone (path zone) -> zone",
      "zone", lambda: refused("Zone/x", W(lane="zone", zone="zone", owns=(), lanes=BARE, zone_docs={})))

# ---- a walled lane's reference docs (S-7): a doc another lane is named for goes to that lane
WD = {"tool": {"path": ".", "owns": ["share"]},
      "AKit": {"path": "packages/kits/AKit", "owns": []},
      "BKit": {"path": "packages/kits/BKit", "owns": []},
      "mootx01": {"path": "apps/mootx01", "owns": []}}


def WT(zone_docs=None):   # the walled lane 'tool': zone '.' beside AKit, BKit and mootx01's areas
    return W(lane="tool", zone=".", owns=("share",), lanes=WD, zone_docs=dict(zone_docs or {}))


for name, path, docs, owner in [
    ("walled SPEC", "docs/reference/BKIT_SPEC.md", {}, "BKit"),
    ("walled INTERFACE", "docs/_public/reference/BKit_INTERFACE.md", {}, "BKit"),
    ("walled mapped doc", "docs/reference/INSTALLER_SPEC.md", {"INSTALLER": "apps/mootx01"}, "mootx01"),
    ("walled unowned mapped doc", "docs/reference/GHOST_SPEC.md", {"GHOST": "apps/ghost"}, ORC),
    ("walled unclaimed doc", "docs/reference/NOBODY_SPEC.md", {}, None),
    ("walled non-reference doc", "docs/notes.md", {}, None),
    ("walled folder", "packages/kits/AKit/x.swift", {}, "AKit"),
]:
    check(name, owner, lambda: refused(path, WT(docs)))
# zone-docs names BKit's folder here, so a doc-claim check that ignored walls would not return None.
check("unwalled '.' lane, no other area: BKIT_SPEC.md is None even with a zone-docs claim", None,
      lambda: refused("docs/reference/BKIT_SPEC.md",
                      W(lane="solo", zone=".", owns=(), lanes={"solo": {"path": "."}},
                        zone_docs={"BKIT": "packages/kits/BKit"})))

# ---- load_walls: fallbacks, the zone-docs.json override, stripping, a team.json
FB = ([], False, True, False, None)
for name, team_json in [("none", None), ("missing", MISSING), ("bad JSON", BAD), ("no lanes", NOLANES)]:
    check(f"load_walls fallback: {name}", FB, lambda: fallback(team_json))


def mx_loaded():
    return load(lane="mootx01", zone="apps/mootx01", owns=[], team_json=INSTF, codeteam_home=HOME)


def ins_loaded():
    return load(lane="installer", zone="packages/installer", owns=[], team_json=INSTF, codeteam_home=HOME)


check("zone-docs.json: INSTALLER_SPEC.md is apps/mootx01's (owns_doc for mootx01)", True,
      lambda: mx_loaded().owns_doc("docs/reference/INSTALLER_SPEC.md"))
check("zone-docs.json: installer is refused INSTALLER_SPEC.md, owner mootx01", (False, "mootx01"),
      lambda: (ins_loaded().owns_doc("docs/reference/INSTALLER_SPEC.md"),
               refused("docs/reference/INSTALLER_SPEC.md", ins_loaded())))
check("zone-docs.json: a key starting with _ is ignored (DOC_SPEC.md is not mootx01's)", False,
      lambda: mx_loaded().owns_doc("docs/reference/DOC_SPEC.md"))
check("load_walls strips '/' and whitespace from zone and owns", ("v2", ("bin/zone-tool", "share/*.py")),
      lambda: (lambda w: (w.zone, tuple(w.owns)))(load(lane="v2", zone="/v2/ ", owns=[" bin/zone-tool/ ", "share/*.py/"],
                                                      team_json=TEAMF, codeteam_home=EMPTY)))
check("load_walls keeps team.json's lanes as they are", TEAM, lambda: teamw().lanes)
check("load_walls on a team.json shaped like team/team.json: zone lane walled, bin/codeteam -> cli, "
      "bin/zone-tool may be edited", (True, "cli", None),
      lambda: (teamw().walled(), refused("bin/codeteam", teamw()), refused("bin/zone-tool", teamw())))

# ---- orchestrator_owns (S-8): a path the orchestrator owns is refused, ahead of every lane's rule
def ORC_W(lane, zone, owns, lanes, orc):
    return W(lane=lane, zone=zone, owns=tuple(owns), lanes=lanes, zone_docs={},
             orchestrator_owns=tuple(orc))


def ZLO(*orc):   # the walled zone lane (zone '.' beside TEAM's areas) with orchestrator_owns orc
    return ORC_W("zone", ".", ZONE_OWNS, TEAM, orc)


def VO(*orc):    # the zoned v2 lane (TEAM) with orchestrator_owns orc
    return ORC_W("v2", "v2", (), TEAM, orc)


def loaded(manifest):   # the walled zone lane built from the files, with manifest as its manifest
    return load(lane="zone", zone=".", owns=list(ZONE_OWNS), team_json=TEAMF, codeteam_home=EMPTY,
                manifest=manifest)


def probe(w):   # the manifest's list, and four answers that must stay as they were without it
    return (w.orchestrator_owns, refused("bin/codeteam", w), refused("share/x.py", w), refused("v2/x", w))


UNCHANGED = ((), "cli", None, "v2")   # probe() of the walled zone lane with no orchestrator_owns

ORC_TOML = tmp / "orc.toml"   # the key at top level, before the [[lanes]] table
ORC_TOML.write_text('product = "codeteam"\n'
                    'orchestrator_owns = ["share/claude-hooks", "docs/reference/ZONE_SPEC.md"]\n'
                    '\n[[lanes]]\nname = "zone"\npath = "."\n')
STRIP_TOML = tmp / "strip.toml"
STRIP_TOML.write_text('orchestrator_owns = [" /share/x/ ", "", "   ", "docs/reference/ZONE_SPEC.md"]\n')
NOKEY_TOML = tmp / "nokey.toml"
NOKEY_TOML.write_text('product = "codeteam"\n\n[[lanes]]\nname = "zone"\npath = "."\n')
NONLIST_TOML = tmp / "nonlist.toml"
NONLIST_TOML.write_text('orchestrator_owns = "share/claude-hooks"\n')
BADT = tmp / "bad-manifest.toml"
BADT.write_text('orchestrator_owns = [\n')
NOFILE_TOML = tmp / "no-such-manifest.toml"
DIRM = tmp / "manifest-is-a-folder"
DIRM.mkdir()
SHARED_TOML = tmp / "shared.toml"
SHARED_TOML.write_text('lane_shared = [" /Cargo.toml/ ", "", "  ", "rust-toolchain.toml"]\n')
BOTH_TOML = tmp / "both.toml"
BOTH_TOML.write_text('orchestrator_owns = [" /protected/ "]\n'
                     'lane_shared = [" /Cargo.toml/ ", "rust-toolchain.toml"]\n')
SHARED_NONLIST_TOML = tmp / "shared-nonlist.toml"
SHARED_NONLIST_TOML.write_text('lane_shared = "Cargo.toml"\n')

for name, walls, shared, path, expected in [
    ("zoned Cargo.toml", VO, ("Cargo.toml",), "Cargo.toml", None),
    ("walled other area", ZLO, ("v2/x",), "v2/x", None),
    ("zoned empty", VO, (), "Cargo.toml", ORC),
    ("zoned case mismatch", VO, ("Cargo.toml",), "cargo.toml", ORC),
    ("zoned shared folder", VO, ("shared",), "shared", None),
    ("zoned shared folder child", VO, ("shared",), "shared/x.txt", None),
]:
    check(f"lane_shared refused_by {name}", expected,
          lambda: refused(path, dataclasses.replace(walls(), lane_shared=shared)))
for name, walls in [("walled", ZLO), ("zoned", VO)]:
    check(f"lane_shared refused_by orchestrator wins {name}", ORC,
          lambda: refused("Cargo.toml", dataclasses.replace(walls("Cargo.toml"), lane_shared=("Cargo.toml",))))

check("load_walls lane_shared strips entries, drops empties, and keeps order",
      ("Cargo.toml", "rust-toolchain.toml"), lambda: loaded(SHARED_TOML).lane_shared)
check("load_walls reads orchestrator_owns and lane_shared from one manifest",
      (("protected",), ("Cargo.toml", "rust-toolchain.toml")),
      lambda: (lambda w: (w.orchestrator_owns, w.lane_shared))(loaded(BOTH_TOML)))
check("load_walls lane_shared with no manifest argument", (), lambda: teamw().lane_shared)
for name, manifest in [("missing", NOFILE_TOML), ("directory", DIRM), ("bad TOML", BADT),
                       ("no key", NOKEY_TOML), ("non-list", SHARED_NONLIST_TOML)]:
    check(f"load_walls lane_shared manifest {name}", (), lambda: loaded(manifest).lane_shared)

check("load_walls with no manifest argument: orchestrator_owns is (), refused_by as before",
      UNCHANGED, lambda: probe(teamw()))
for name, manifest in [("missing", NOFILE_TOML), ("directory", DIRM), ("bad TOML", BADT),
                       ("no key", NOKEY_TOML), ("non-list", NONLIST_TOML)]:
    check(f"load_walls manifest {name}", UNCHANGED, lambda: probe(loaded(manifest)))
check("load_walls reads the top-level orchestrator_owns list from the manifest, order kept",
      ("share/claude-hooks", "docs/reference/ZONE_SPEC.md"), lambda: loaded(ORC_TOML).orchestrator_owns)
check("load_walls strips whitespace and '/' from orchestrator_owns entries and drops empties",
      ("share/x", "docs/reference/ZONE_SPEC.md"), lambda: loaded(STRIP_TOML).orchestrator_owns)
check("manifest entry share/claude-hooks: share/claude-hooks/lane_walls.py is ORCHESTRATOR, from the file",
      ORC, lambda: refused("share/claude-hooks/lane_walls.py", loaded(ORC_TOML)))

# Orchestrator ownership takes precedence over lane ownership, including case-only matches.
for name, walls, entry, path, expected in [
    ("zoned folder", VO, "model/benchmarks", "model/benchmarks/x.py", ORC),
    ("zoned folder control", VO, None, "model/benchmarks/x.py", "model-benchmarks"),
    ("exact file", VO, "v2/DECISIONS.md", "v2/DECISIONS.md", ORC),
    ("file sibling", VO, "v2/DECISIONS.md", "v2/DECISIONS.md.bak", None),
    ("file control", VO, None, "v2/DECISIONS.md", None),
    ("glob", ZLO, "share/*.py", "share/a.py", ORC),
    ("glob non-match", ZLO, "share/*.py", "share/a.txt", None),
    ("walled case-only", ZLO, "share", "SHARE/x", ORC),
    ("walled case control", ZLO, None, "SHARE/x", None),
    ("zoned case-only", VO, "V2/DECISIONS.md", "v2/decisions.md", ORC),
    ("zoned case control", VO, None, "v2/decisions.md", None),
    ("ahead of own area", ZLO, "share/claude-hooks", "share/claude-hooks/lane_walls.py", ORC),
    ("own area control", ZLO, None, "share/claude-hooks/lane_walls.py", None),
    ("ahead of own zone", VO, "v2/codeteam2.py", "v2/codeteam2.py", ORC),
    ("ahead of lockfile", VO, "Cargo.lock", "Cargo.lock", ORC),
    ("lockfile sibling", VO, "Cargo.lock", "v2/sub/Cargo.lock", None),
    ("lockfile control", VO, None, "Cargo.lock", None),
    ("walled folder", ZLO, "model/benchmarks", "model/benchmarks/x.py", ORC),
    ("walled folder control", ZLO, None, "model/benchmarks/x.py", "model-benchmarks"),
]:
    check(name, expected, lambda: refused(path, walls(*((entry,) if entry is not None else ()))))
check("ahead of own owns: zoned kit with entry bin/zone-tool -> ORCHESTRATOR for bin/zone-tool/sub/x.sh, without it None",
      (ORC, None), lambda: (refused("bin/zone-tool/sub/x.sh", ORC_W("kit", "packages/kit", ("share/*.py", "bin/zone-tool"),
                                                                  KIT, ("bin/zone-tool",))),
                            refused("bin/zone-tool/sub/x.sh", KITW())))
check("ahead of own reference doc: zone lane (zone 'zone') with entry docs/reference/ZONE_SPEC.md -> ORCHESTRATOR, without it None",
      (ORC, None), lambda: (refused("docs/reference/ZONE_SPEC.md", ORC_W("zone", "zone", (), BARE, ("docs/reference/ZONE_SPEC.md",))),
                            refused("docs/reference/ZONE_SPEC.md", ORC_W("zone", "zone", (), BARE, ()))))
check("Walls.lockfile: entry Cargo.lock -> the root Cargo.lock is not one, v2/sub/Cargo.lock still is, both are without it",
      (False, True, True), lambda: (VO("Cargo.lock").lockfile("Cargo.lock"), VO("Cargo.lock").lockfile("v2/sub/Cargo.lock"),
                                    VO().lockfile("Cargo.lock")))

# The unwalled '.' lane with no other area.
check("unwalled '.' lane with no other lane's area: entry v2/x -> ORCHESTRATOR, without it None",
      (ORC, None), lambda: (refused("v2/x", W(lane="solo", zone=".", owns=(), lanes=SOLO, zone_docs={},
                                             orchestrator_owns=("v2/x",))),
                            refused("v2/x", solo())))

# docs/internal/reference (Q-8): own and other SPECs, with non-reference paths.
for name, path, expected in [
    ("own", "docs/internal/reference/AKIT_SPEC.md", True),
    ("other", "docs/internal/reference/BKIT_SPEC.md", False),
    ("outside", "docs/internal/AKIT_SPEC.md", False),
    ("nested", "docs/internal/other/AKIT_SPEC.md", False),
]:
    check(f"internal owns_doc {name}", expected, lambda: AK().owns_doc(path))
for name, walls, path, expected in [
    ("own", AK, "docs/internal/reference/AKIT_SPEC.md", None),
    ("other", AK, "docs/internal/reference/BKIT_SPEC.md", "BKit"),
    ("other walled", WT, "docs/internal/reference/BKIT_SPEC.md", "BKit"),
    ("outside", AK, "docs/internal/AKIT_SPEC.md", ORC),
]:
    check(f"internal refused {name}", expected, lambda: refused(path, walls()))

# ---- Walls.orchestrator_owned (REQUEST #1015, contract A): the answer the unwalled '.' lane's guard
# uses. True when rel matches an entry of orchestrator_owns the way owns matches (the folder and what is
# under it, an exact file, a glob), or matches with case folded on both sides. VO(*orc) is the zoned v2
# lane (TEAM) with orchestrator_owns orc; the lane does not matter to this method.
for name, entries, path, expected in [
    ("folder child", ("teams",), "teams/x.toml", True),
    ("folder itself", ("teams",), "teams", True),
    ("exact file", ("v2/DECISIONS.md",), "v2/DECISIONS.md", True),
    ("file sibling", ("v2/DECISIONS.md",), "v2/DECISIONS.md.bak", False),
    ("glob match", ("share/*.py",), "share/a.py", True),
    ("glob non-match", ("share/*.py",), "share/a.txt", False),
    ("other path", ("teams",), "bin/foo", False),
    ("folder sibling", ("teams",), "teamsx/y", False),
    ("case-only", ("teams",), "Teams/x.toml", True),
    ("empty child", (), "teams/x.toml", False),
    ("empty folder", (), "teams", False),
]:
    check(f"orchestrator_owned: {name}", expected, lambda: VO(*entries).orchestrator_owned(path))

# ---- import: no environment read and no file read at import
TRAP = r'''
import builtins, dataclasses, fnmatch, importlib.util, io, json, os, pathlib, re, sys, typing

class Trap:
    def __getattr__(self, name):
        raise RuntimeError("reads the environment: " + name)
    def __getitem__(self, key):
        raise RuntimeError("reads the environment: " + str(key))
    def __contains__(self, key):
        raise RuntimeError("reads the environment")
    def __iter__(self):
        raise RuntimeError("reads the environment")
    def __len__(self):
        raise RuntimeError("reads the environment")

def no_file(*a, **k):
    raise RuntimeError("reads a file at import")

os.environ = Trap()
builtins.open = no_file
io.open = no_file
pathlib.Path.open = no_file
pathlib.Path.read_text = no_file
spec = importlib.util.spec_from_file_location("lane_walls", sys.argv[1])
loaded = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loaded)
print("IMPORT-OK")
'''


def trapped():
    r = subprocess.run([sys.executable, "-I", "-B", "-c", TRAP, os.path.join(share, "lane_walls.py")],
                       capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip().endswith("IMPORT-OK"):
        return "IMPORT-OK"
    err = (r.stderr.strip().splitlines() or ["no output"])[-1]
    return f"exit {r.returncode}: {err}"


check("import reads no environment and no file", "IMPORT-OK", trapped)

print(f"== lane-walls: {PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
PY
