from pathlib import Path

from dan.landing.shared.commands import git, out
from dan.ports.landing import LandingPorts


def guarded_refs(team):
    refs = [f"refs/heads/{team.landing}", f"refs/heads/{team.integration}"]
    if team.c("guard_base", True):
        refs.append(f"refs/heads/{team.m.get('base', 'main')}")
    return list(dict.fromkeys(refs))


UNION_LOGS = ("CHANGELOG.md", "*_CHANGELOG.md")  # changelogs only: DECISIONS.md and RULINGS.md merge as plain text
UNION_MARK = "# codeteam: append-only logs merge by union"
UNION_END = "# codeteam: end of append-only logs"


def union_family(pattern: str) -> str:
    """The union log family a path pattern names, by its last component: CHANGELOG, or ""."""
    return "CHANGELOG" if "CHANGELOG" in pattern.rstrip("/").rsplit("/", 1)[-1].upper() else ""


def product_union_families(ports: LandingPorts, team) -> set[str]:
    """The log families the product's own tracked .gitattributes (on integration, else the base) gives a merge
    attribute. The product decides how those merge; codeteam's info/attributes, which outranks .gitattributes, leaves
    them alone (Orc-Moot #3998, D358: moot's R-244 keeps its root release notes, generated plugin log and per-document
    changelogs out of union, and codeteam's CHANGELOG.md and *_CHANGELOG.md lines overrode that in every worktree)."""
    for ref in (team.integration, team.m.get("base", "main")):
        r = git(ports, team.repo, "show", f"{ref}:.gitattributes", check=False)
        if r.returncode == 0:
            break
    else:
        return set()
    out = set()
    for line in (r.stdout or "").splitlines():
        words = line.split()
        if len(words) < 2 or words[0].startswith("#"):
            continue
        if any(w.lstrip("-!") == "merge" or w.startswith("merge=") for w in words[1:]):
            out.add(union_family(words[0]))
    return out - {""}


def install_union_logs(ports: LandingPorts, common, decided=frozenset()):
    """Changelogs merge by union in every worktree (info/ is shared), so two work orders that each add an entry never
    clash (Bob, 2026-11-08: a shared append-only log bounced six landings in a morning). The block is rewritten when it
    differs, so a change to UNION_LOGS reaches teams that have the old list, and a line codeteam once wrote and no
    longer does (DECISIONS.md, RULINGS.md) is dropped. A family in `decided` (the product's own .gitattributes sets its
    merge, product_union_families) is left out of the block. Returns True when it wrote the file, False when its text
    was already right."""
    f = common / "info" / "attributes"
    ports.files.ensure_folder(f.parent)
    ours = {
        f"{p} merge=union" for p in (*UNION_LOGS, "DECISIONS.md", "RULINGS.md")
    }  # every pattern codeteam ever wrote
    old = ports.files.read_text(f) if ports.files.exists(f) else None
    keep, inside = [], False
    for line in (old or "").splitlines():
        if line.startswith(UNION_MARK):
            inside = True
            continue
        if line.startswith(UNION_END):
            inside = False
            continue
        if inside and line in ours:
            continue  # codeteam's own line: rewritten below; anything else in the file stays (#1891)
        inside = inside and line in ours
        keep.append(line)
    new = (
        "".join(x + "\n" for x in keep)
        + UNION_MARK
        + ", so two work orders adding entries never clash\n"
        + "".join(f"{p} merge=union\n" for p in UNION_LOGS if union_family(p) not in decided)
        + UNION_END
        + "\n"
    )
    if new == old:
        return False
    ports.files.write_text(f, new)
    return True


def cmd_install_hook(ports: LandingPorts, team, a):
    common = Path(out(ports, team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    wrote = install_union_logs(ports, common, product_union_families(ports, team))  # SPEC v5.5 §11 step 1; Kong #27343
    # Wuji's guard (ccwuji guard install) owns the refs; codeteam-land's config hook refuses every ccwuji land
    # ("only codeteam-land moves refs/heads/integration"), so it is removed, never written (creator hotfix
    # 2026-12-08, Mortar #27225/#27306: keep-sync's install-hook put it back after creator unset it).
    keys = r"^hook\.codeteam-land\."
    was_set = git(ports, team.repo, "config", "--local", "--get-regexp", keys, check=False).stdout.strip()
    for key in ("hook.codeteam-land.event", "hook.codeteam-land.command"):
        git(ports, team.repo, "config", "--local", "--unset-all", key, check=False)
    left = git(ports, team.repo, "config", "--local", "--get-regexp", keys, check=False).stdout.strip()
    if left:
        raise SystemExit(f"history ccwuji: codeteam-land's config hook could not be removed: {left}")
    if not wrote and not was_set:  # the union logs were right and no hook key was set: nothing changed
        ports.emit("install-hook: already done")
        return
    ports.emit("history ccwuji: codeteam-land's config hook is not set; Wuji's guard holds the refs")
