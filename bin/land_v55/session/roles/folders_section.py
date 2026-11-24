from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def folders_section(t, team, name):
    """The 'Your folders' and 'Housekeeping' sections for one session's role file."""
    led, sp = t.ledger(name), t.scratchpad(name)
    rows = []
    tier = t.tier_of(name)
    if not tier and name in t.assistants:
        rows.append((t.assistant_home(name), "Your checkout: your own home."))
    elif tier and host.landing(t) and tier in ("exchange", "integration"):
        rows.append((t.session_dir(name), "Your folder. There is no exchange or integration checkout (spec v5): "
                                          "read a work order's diff with the command its REQUEST gives."))
    elif tier:
        others = [t.display(x) for x in t.staff() if x != name and t.tier_of(x) == tier]
        shared = f" Shared with {', '.join(others)}." if others else ""
        rows.append((t.tier_wt(tier), f"Your checkout, on `{t.tier_branch(tier)}`.{shared}"))
        if tier == "design" and (name == "orc" or t.assistants.get(name, {}).get("role") == "designer") and host.landing(t):
            rows.append((t.root / "wo", "Every work order tree; yours to read, and `orc` ones to work in"))
        elif tier == "design" and (name == "orc" or t.assistants.get(name, {}).get("role") == "designer"):
            for low in t.tiers()[1:]:
                rows.append((t.tier_wt(low), f"The `{t.tier_branch(low)}` checkout; yours to work in when needed"))
            rows.append((t.root / "workcrews", "Every lane and worker checkout; yours to work in when needed"))
    elif host.landing(t) and not team["lanes"][name].get("ref"):
        rows.append((t.root / "wo" / name, "Your work order trees, one per work order, cut from "
                                            f"`{t.base if host.lab_lands(t) else t.integration}` by codeteam when a lead "
                                            "starts; deleted when it lands."))
    else:
        r = team["lanes"][name]
        rows.append((host.lane_wt(t, name, r), f"Your lane worktree on `{host.lane_branch(t, name, r)}`. "
                                          "Features squash into it; push-up runs here."))
        if not r.get("ref"):
            rows.append((t.unit_wt(name, "<feature>"),
                         f"Worker worktrees, one per feature, on `unit/{name}/<feature>`. "
                         f"Create each with `{t.cmd('unit')} {name} <feature>`."))
        if r.get("workdir"):
            rows.append((host.Path(r["workdir"]).expanduser(), "Your data folder, outside git"))
    for lname, target in t.session_links.items():
        rows.append((t.session_dir(name) / lname, f"Link to `{t.expand(target)}`"))
    rows.append((led, "Medium-term records: `channel.log`, `issues.md`, `reports/`, `memory/`"))
    rows.append((sp, "Temporary files. `TMPDIR` points here. Excluded from Time Machine."))
    table = "\n".join(f"| `{p_}` | {u} |" for p_, u in rows)
    steps = []
    if name in team["lanes"] and not team["lanes"][name].get("ref") and not host.landing(t):
        steps.append(f"When {t.orc_name()} approves a feature, remove its worker worktree with "
                     f"`{t.cmd('retire')} {name} <feature>`.")
    # Role text, not launch code: roles re-render at every launch, and only the seat sees its
    # task list, so only the seat knows the items are on it before the file moves.
    retire = ""
    if (led / "todo.md").exists():
        retire = (f"\n\nOnce, at this start: put the open items of `{led / 'todo.md'}` on your task list, then "
                  f"`mkdir -p {led / 'retired'}` and move the file to `{led / 'retired' / 'todo.md'}` "
                  "(if a file of that name is already there, add today's date to the new name); never delete it.")
    steps += [f"Empty `{sp}`.",
              "Move finished items in `issues.md` under `## Closed`, with the date, and mark done tasks "
              "completed on your task list.",
              f"Move reports for {'landed' if host.lab_lands(t) else 'promoted'} work into `{led / 'reports' / 'archive'}`."]
    steps_txt = "\n".join(f"{i}. {x}" for i, x in enumerate(steps, 1))
    return ("\n## Your folders\n\nWork only in these folders.\n\n| Folder | Use |\n|---|---|\n"
            f"{table}{retire}\n\n## Housekeeping\n\nAfter each {'landing' if host.landing(t) else 'push-up'} or finished job, "
            f"no message about it:\n\n{steps_txt}\n")
