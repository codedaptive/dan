from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def discover_lanes(t: Team, base_ref: str) -> dict:
    """Lane name -> lane record.

    Lane kinds in the manifest:
      glob = "packages/kits/*"           one directory lane per match
      path = "benchmark-ee"              one directory lane
      name = "training", path = "."      a function lane: whole repo, walls = its job
      name = "tooling", path = ".", owns = ["tools", "Makefile"]   whole repo, walls = these paths
      name = "harness", repo = "...", ref = "..."   pinned to another repo's ref
    Optional on any: role (default "owner"), job, guide (default <path>/AGENTS.md),
    workdir (a folder outside the repo where the session starts, such as a data
    folder; code changes still go through the lane's worktree), jin_checks (a ccjin
    team's check ids by level, e.g. { unit = ["typecheck"] }; the record carries it
    only when the entry has it).
    """
    lanes = {}

    def add(name, rec):
        if name in lanes and lanes[name]["path"] != rec["path"]:
            host.sys.exit(f"lane name clash '{name}': {lanes[name]['path']} and {rec['path']}")
        lanes[name] = rec

    def record(spec, name, path):
        guide = spec.get("guide") or (f"docs/lanes/{name}.md" if path == "." else f"{path}/AGENTS.md")
        return {"path": path, "role": spec.get("role", "owner"),
                "job": spec.get("job", ""), "guide": guide,
                "repo": spec.get("repo", ""), "ref": spec.get("ref", ""),
                "workdir": spec.get("workdir", ""), "owns": spec.get("owns", []), "test": spec.get("test", ""),
                **({"jin_checks": spec["jin_checks"]} if "jin_checks" in spec else {})}

    for spec in t.lane_specs:
        if spec.get("repo"):
            repo = host.Path(spec["repo"]).expanduser()
            name = spec.get("name") or host.sys.exit(f"pinned lane needs a name: {spec}")
            ref = spec.get("ref") or host.sys.exit(f"pinned lane '{name}' needs a ref")
            if not host.ref_exists(repo, ref):
                host.warn(f"lane '{name}': ref {ref} not found in {repo}; skipped")
                continue
            add(name, record(spec, name, spec.get("path", ".")))
        elif "glob" in spec:
            g = spec["glob"].strip("/")
            parent, pattern = g.rsplit("/", 1) if "/" in g else ("", g)
            ref = f"{base_ref}:{parent}" if parent else base_ref
            r = host.git(t.repo, "ls-tree", "-d", "--name-only", ref, check=False)
            if r.returncode:
                host.warn(f"lane glob '{g}': '{parent}' is not in {base_ref}; skipped")
                continue
            for name in r.stdout.split():
                if host.fnmatch.fnmatch(name, pattern):
                    add(name, record(spec, name, f"{parent}/{name}" if parent else name))
        elif "path" in spec:
            p = spec["path"].strip("/") or "."
            name = spec.get("name") or host.Path(p).name
            if p != "." and host.git(t.repo, "cat-file", "-e", f"{base_ref}:{p}", check=False).returncode:
                host.warn(f"lane path '{p}' is not in {base_ref}; skipped")
                continue
            for x in spec.get("owns", []):
                if host.git(t.repo, "cat-file", "-e", f"{base_ref}:{x}", check=False).returncode:
                    host.warn(f"lane '{name}': owned path '{x}' is not in {base_ref}")
            add(name, record(spec, name, p))
    return dict(sorted(lanes.items()))
