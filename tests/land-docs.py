#!/opt/homebrew/bin/python3 -u
"""codeteam-land: the API delta (h), the docs pass after landing (a), file references (e) and docs-only landings
(Bob, 2026-11-07). A throwaway repo with one zone, A, holding Swift and Rust sources and a SPEC and INTERFACE."""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LAND = str(Path(__file__).resolve().parents[1] / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="land-docs-"))
REPO, ROOT = W / "repo", W / "team"
TODAY = dt.date.today().isoformat()
fails = 0


def sh(cmd, cwd=REPO, check=True):
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"setup failed: {cmd}\n{r.stdout}{r.stderr}")
    return r


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


def land(*args, env=None):
    e = {k: v for k, v in os.environ.items() if k != "CODETEAM_SESSION"}
    e.update(env or {})
    return subprocess.run([LAND, str(W / "team.toml"), *args], capture_output=True, text=True, env=e)


def doc(version, body="Text."):
    return f"---\nversion: {version}\nstatus: active\ndate: 2026-01-01\ndescription: x\n---\n\n# Doc\n\n{body}\n\n## Changelog\n\n### {version} -- 2026-01-01\n\nOld entry.\n"


def wo(name, edits, review=True, msg=None):
    tree = Path(land("wo-cut", "A", name).stdout.strip())
    for path, text in edits.items():
        (tree / path).parent.mkdir(parents=True, exist_ok=True)
        if text is None:
            (tree / path).unlink()
        else:
            (tree / path).write_text(text)
    sh(f"git add -A && git -c user.email=t@t -c user.name=l commit -qm '{msg or name}'", cwd=tree)
    r = land("land", name)
    if review:
        land("verdict", name, "land", "--reason", "ok", env={"CODETEAM_SESSION": "Kong"})
    return json.loads((ROOT / "land" / "wo" / f"{name}.json").read_text()), r


def front(path):
    text = sh(f"git show integration:{path}").stdout
    head = text.split("\n---", 1)[0]
    return {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in head.splitlines()[1:] if ":" in l)}, text


def run_queue(times=3):
    for _ in range(times):
        land("queue-run", "--once")


SWIFT = "public func open() {}\npublic func keep() {}\nfunc helper() {}\n"
RUST = "pub fn read() {}\npub struct Row;\n"
REPO.mkdir()
for path, text in {"A/Sources/a.swift": SWIFT, "A/Sources/b.swift": "public func other() {}\n",
                   "A/rust/src/lib.rs": RUST, "A/Package.swift": "// swift package\n",
                   "docs/reference/A_SPEC.md": doc("1.2.0"), "docs/reference/A_INTERFACE.md": doc("1.3.0"),
                   "A/docs/guide.md": doc("2.0.0"), "A/notes.md": "# Notes, ungoverned\n"}.items():
    (REPO / path).parent.mkdir(parents=True, exist_ok=True)
    (REPO / path).write_text(text)
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init && git branch integration")
(W / "team.toml").write_text(f'''repo = "{REPO}"
integration = "integration"
worktree_root = "{ROOT}"
[[lanes]]
name = "A"
path = "A"
[land]
check = ""
test = "echo {{zone}} >> {W / 'gate.log'}"
gates = ""
seed_index = false
interface = false
codegraph = false
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
bob_notify = "true"
[land.docs]
enabled = true
''')
land("install-hook")
notes = lambda: (W / "notify.log").read_text() if (W / "notify.log").exists() else ""
gates = lambda: (W / "gate.log").read_text().count("A") if (W / "gate.log").exists() else 0

print("== the API delta (h)")
rec, _ = wo("rm", {"A/Sources/a.swift": "public func keep() {}\nfunc helper() {}\n"})
t("a removed public func is removed", any("open" in x for x in rec["api"]["removed"]), rec["api"])
rec, _ = wo("mv", {"A/Sources/a.swift": "public func open() {}\nfunc helper() {}\n",
                   "A/Sources/b.swift": "public func other() {}\npublic func keep() {}\n"}, review=False)
t("a public func moved to another file of the zone is not removed", not rec["api"]["removed"] and not rec["api"]["added"], rec["api"])
rec, _ = wo("sig", {"A/rust/src/lib.rs": "pub fn read(limit: u32) {}\npub struct Row;\n"}, review=False)
t("a changed signature is changed", any("read" in x for x in rec["api"]["changed"]), rec["api"])
rec, _ = wo("add", {"A/rust/src/lib.rs": "pub fn read() {}\npub struct Row;\npub fn write() {}\n"}, review=False)
t("a new pub fn is added", any("write" in x for x in rec["api"]["added"]), rec["api"])
t("Kong's review request carries the delta", "Public API: removed: func open" in notes(), notes()[-300:])
for x in ("mv", "sig", "add"):
    land("land-hold", x)

print("== the docs pass (a)")
run_queue()
spec, spec_text = front("docs/reference/A_SPEC.md")
iface, _ = front("docs/reference/A_INTERFACE.md")
t("a removal bumps the zone's SPEC and INTERFACE to one new MAJOR (the higher of the two, bumped)",
  spec.get("version") == "2.0.0" and iface.get("version") == "2.0.0", (spec, iface))
t("their date is today, and the changelog entry names the removal, newest first",
  spec.get("date") == TODAY and spec_text.index(f"### 2.0.0 -- {TODAY}") < spec_text.index("### 1.2.0") and
  "Removed: func open" in spec_text, spec_text[-400:])
t("the docs pass landed as its own work order", "docs-rm" in sh("git log --format=%s integration").stdout)
n0 = gates()
rec, _ = wo("guide", {"A/docs/guide.md": doc("2.0.0", "Changed text, version left alone.")})
run_queue()
g, g_text = front("A/docs/guide.md")
t("a governed doc changed without its bump gets a PATCH bump and an entry", g.get("version") == "2.0.1" and
  f"### 2.0.1 -- {TODAY}" in g_text, g)
t("a docs-only landing runs no build and no tests", gates() == n0 + 0 or gates() == n0, (n0, gates()))
rec, _ = wo("bumped", {"A/docs/guide.md": doc("3.0.0", "Author bumped it.")})
run_queue()
t("a doc the work order bumped itself is left alone", front("A/docs/guide.md")[0].get("version") == "3.0.0")
rec, _ = wo("plain", {"A/notes.md": "# Notes, ungoverned\nmore\n"})
run_queue()
t("an ungoverned doc gets no pass", "docs-plain" not in sh("git log --format=%s integration").stdout)
land("land-hold", "add")
land("verdict", "add", "land", "--reason", "ok", env={"CODETEAM_SESSION": "Kong"})
run_queue()
iface, _ = front("docs/reference/A_INTERFACE.md")
t("an addition bumps the zone's docs MINOR", iface.get("version") == "2.1.0", iface)

print("== one version for a zone's documents; an order's own version stands (2026-11-10)")
spec0 = front("docs/reference/A_SPEC.md")[0]["version"]
_, iface_text = front("docs/reference/A_INTERFACE.md")
wo("ifaceonly", {"docs/reference/A_INTERFACE.md": iface_text.replace("# Doc", "# Doc\n\nOne more line.", 1)},
   msg="Interface: say what open returns")
run_queue()
spec, spec_text = front("docs/reference/A_SPEC.md")
iface, iface_text = front("docs/reference/A_INTERFACE.md")
t("an INTERFACE changed without its bump moves SPEC and INTERFACE together to one PATCH",
  spec.get("version") == iface.get("version") != spec0 and spec["version"].split(".")[:2] == spec0.split(".")[:2], (spec0, spec, iface))
t("the entry is the work order's own commit subject, not its id",
  "Interface: say what open returns" in iface_text and "\nifaceonly" not in iface_text.split("## Changelog")[1][:200], iface_text[-300:])
major = str(int(spec["version"].split(".")[0]) + 1) + ".0.0"
bump = lambda text: text.replace(f"version: {spec['version']}", f"version: {major}", 1)
wo("ownver", {"docs/reference/A_SPEC.md": bump(spec_text), "docs/reference/A_INTERFACE.md": bump(iface_text),
              "A/Sources/a.swift": "public func newThing() {}\n"}, msg="Add newThing, 3.0.0 by the order")
run_queue()
spec, _ = front("docs/reference/A_SPEC.md")
iface, _ = front("docs/reference/A_INTERFACE.md")
t("an order that set its zone's version itself is not bumped again", spec.get("version") == major == iface.get("version"), (spec, iface))

print("== file references (e)")
wo("refs", {"A/notes.md": "# Notes, ungoverned\nSee a.swift and A/Sources/b.swift:400, and A/Sources/gone.swift:12.\n"})
run_queue()
line = next((l for l in reversed(notes().splitlines()) if "naming files that do not exist" in l), "")
n_notes = notes().count("naming files that do not exist")
wo("swiftnames", {"A/notes.md": "# Notes\n`AuditGate.contentID`, `Substrate.mutate` and `[package.metadata.moot-test]`.\n"})
run_queue()
t("Swift member names and a TOML table name are not read as missing files",
  notes().count("naming files that do not exist") == n_notes, notes()[-300:])
t("a missing file is reported to the zone; a file name, or a path with any line number, is enough",
  "gone.swift" in line and "b.swift" not in line and "a.swift" not in line.replace("gone.swift", ""), line)

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
