from __future__ import annotations

import re
import sys
from pathlib import Path

from dan.manifest.landing import land_v55, landing
from dan.runtime.policy import approval_mode, review_mode
from dan.runtime.roles_landing import designer_landing, land_template

from .resources import Resources


class Roles(Resources):
    from dan.runtime.roles_landing import land_cmd

    def base_recipients(self, t):
        """Who hears that the base branch moved: tier_recipient(t), and each managed
        backporter, whose role ships the base when that PUSHED lands on General. An
        external backporter is told on its own channel instead (cmd_promote)."""
        ships = [x for x, a in t.assistants.items() if t.managed(x) and a.get("role", x).lower() == "backporter"]
        return ",".join([self.tier_recipient(t), *ships])

    @staticmethod
    def coord_name(lane):
        """Lane sessions are coordinators; the team has one orchestrator."""
        return f"Coord-{lane}"

    @staticmethod
    def deciders(t):
        """The sessions whose READY a move up needs."""
        return [t.orc_name(), *[x for x in (t.builder, t.guard) if x]]

    @staticmethod
    def docs_model(t) -> str:
        """The docs seat's model: the manifest's `[land] docs_model`, else claude-haiku-4-5 (SPEC v5.5 §26 step 2)."""
        return (t.m.get("land") or {}).get("docs_model") or "claude-haiku-4-5"

    def folders_section(self, t, team, name):
        """The 'Your folders' and 'Housekeeping' sections for one session's role file."""
        led, sp = t.ledger(name), t.scratchpad(name)
        rows = []
        tier = t.tier_of(name)
        if not tier and name in t.assistants:
            rows.append((t.assistant_home(name), "Your checkout: your own home."))
        elif tier and landing(t) and tier in ("exchange", "integration"):
            rows.append(
                (
                    t.session_dir(name),
                    "Your folder. There is no exchange or integration checkout (spec v5): "
                    "read a work order's diff with the command its REQUEST gives.",
                )
            )
        elif tier:
            others = [t.display(x) for x in t.staff() if x != name and t.tier_of(x) == tier]
            shared = f" Shared with {', '.join(others)}." if others else ""
            rows.append((t.tier_wt(tier), f"Your checkout, on `{t.tier_branch(tier)}`.{shared}"))
            if (
                tier == "design"
                and (name == "orc" or t.assistants.get(name, {}).get("role") == "designer")
                and landing(t)
            ):
                rows.append((t.root / "wo", "Every work order tree; yours to read, and `orc` ones to work in"))
            elif tier == "design" and (name == "orc" or t.assistants.get(name, {}).get("role") == "designer"):
                for low in t.tiers()[1:]:
                    rows.append((t.tier_wt(low), f"The `{t.tier_branch(low)}` checkout; yours to work in when needed"))
                rows.append((t.root / "workcrews", "Every lane and worker checkout; yours to work in when needed"))
        elif landing(t) and not team["lanes"][name].get("ref"):
            rows.append(
                (
                    t.root / "wo" / name,
                    "Your work order trees, one per work order, cut from "
                    f"`{t.base if self.lab_lands(t) else t.integration}` by codeteam when a lead "
                    "starts; deleted when it lands.",
                )
            )
        else:
            r = team["lanes"][name]
            rows.append(
                (
                    self.lane_wt(t, name, r),
                    f"Your lane worktree on `{self.lane_branch(t, name, r)}`. "
                    "Features squash into it; push-up runs here.",
                )
            )
            if not r.get("ref"):
                rows.append(
                    (
                        t.unit_wt(name, "<feature>"),
                        f"Worker worktrees, one per feature, on `unit/{name}/<feature>`. "
                        f"Create each with `{t.cmd('unit')} {name} <feature>`.",
                    )
                )
            if r.get("workdir"):
                rows.append((self.expand(Path(r["workdir"])), "Your data folder, outside git"))
        for lname, target in t.session_links.items():
            rows.append((t.session_dir(name) / lname, f"Link to `{t.expand(target)}`"))
        rows.append((led, "Medium-term records: `channel.log`, `issues.md`, `reports/`, `memory/`"))
        rows.append((sp, "Temporary files. `TMPDIR` points here. Excluded from Time Machine."))
        table = "\n".join(f"| `{p_}` | {u} |" for p_, u in rows)
        steps = []
        if name in team["lanes"] and not team["lanes"][name].get("ref") and not landing(t):
            steps.append(
                f"When {t.orc_name()} approves a feature, remove its worker worktree with "
                f"`{t.cmd('retire')} {name} <feature>`."
            )
        steps += [
            f"Empty `{sp}`.",
            "Move finished items in `issues.md` under `## Closed`, with the date, and mark done tasks "
            "completed on your task list.",
            f"Move reports for {'landed' if self.lab_lands(t) else 'promoted'} work into `{led / 'reports' / 'archive'}`.",
        ]
        steps_txt = "\n".join(f"{i}. {x}" for i, x in enumerate(steps, 1))
        return (
            "\n## Your folders\n\nWork only in these folders.\n\n| Folder | Use |\n|---|---|\n"
            f"{table}{self.retire_todo_step(led)}\n\n## Housekeeping\n\nAfter each {'landing' if landing(t) else 'push-up'} or finished job, "
            f"no message about it:\n\n{steps_txt}\n"
        )

    def lab_lands(self, t) -> bool:
        """A lab that lands with codeteam-land: its integration and landing are its base, and Stage 7 moves nothing."""
        return landing(t) and t.lab

    # codeteam posts nothing to `all`. v2 prompts every awake staff
    # session with a message to `all`, so each post names only the sessions that act on it.
    def ready_recipients(self, t, sender):
        """A READY goes to the other deciders. When the orchestrator is the only decider
        that list is empty and TO cannot be, so it names the orchestrator; deliver() never
        delivers to the sender, so nobody is prompted."""
        return ",".join(x for x in self.deciders(t) if x != sender) or t.orc_name()

    @staticmethod
    def render(template: str, values: dict) -> str:
        for k, v in values.items():
            template = template.replace("{{" + k + "}}", str(v))
        return template

    @staticmethod
    def _jin_checks_refusal(n, r):
        """Why lane `n` of a ccjin team cannot be rendered, or None. Any lane's jin_checks, pinned ones included, must
        hold a non-empty `unit` list of check ids, which select its unit checks. An owns lane (an owns list, or the whole
        repo) has nothing else, since "." selects every zone's checks and a folder path misses the owned files outside it
        (SPEC-tatertot-stage5 §1); a pinned lane (a read-only checkout of another repo's ref) owns no zone, so it may go
        without."""
        checks = r.get("jin_checks")
        if checks:
            unit = checks.get("unit") if isinstance(checks, dict) else None
            if not (isinstance(unit, list) and unit and all(isinstance(x, str) for x in unit)):
                return f"lane '{n}': jin_checks.unit must be a non-empty list of check ids"
        elif (r.get("owns") or r["path"] == ".") and not r.get("ref"):
            return (
                f"lane '{n}': a ccjin team's owns lane needs `jin_checks` with its unit check ids in the manifest "
                "(jin_checks = { unit = [...] }); `ccjin run <path>` cannot select one owns zone "
                "(SPEC-tatertot-stage5 §1)"
            )
        return None

    def _lane_template(self, t, n, r):
        """The role template for lane `n`, or exit naming the lane when there is none or a ccjin team's lane cannot
        select its unit checks."""
        if self.runs_ccjin(t) and (refusal := self._jin_checks_refusal(n, r)):
            sys.exit(refusal)
        if landing(t) and not r.get("ref"):
            # every landing lane, zone or owner, lands the same way: zone-v55.md, which only [land] v55 selects.
            # zone.md is the push-up role, so a landing lane never falls back to it.
            tpl = land_template(self.ports, t, self.ROLES_DIR, "zone")
            if tpl is None:
                sys.exit(
                    f"lane '{n}': no role template {self.ROLES_DIR / 'zone-v55.md'}"
                    if land_v55(t)
                    else f"lane '{n}': no landing role template; a landing lane needs [land] v55"
                )
            return tpl
        tpl = self.ROLES_DIR / ("lane-owner.md" if r["role"] == "owner" else f"{r['role']}.md")
        if not self.ports.files.exists(tpl):
            sys.exit(f"lane '{n}': no role template {tpl}")
        return tpl

    def render_roles(self, t, team):
        self.sync_lanes(t, team)
        lanes = team["lanes"]
        # every lane's template is resolved before any role file is written, so a refused render writes no role file
        tpls = {n: self._lane_template(t, n, r) for n, r in lanes.items()}
        outd = t.home / "roles"
        self.ports.files.ensure_folder(outd)
        common = self.common_values(t)
        rows = "\n".join(
            f"| `{n}` | {r['role']} | `{r['path']}` | {r['job'] or '-'} | `{t.lane_channel(n)}` |"
            for n, r in lanes.items()
        )
        arows = (
            "\n".join(
                f"| `{n}` | {a.get('job', '')} | `{t.assistant_cwd(n)}` | `{t.assistant_channel(n)}` |"
                for n, a in t.assistants.items()
            )
            or "| - | - | - | - |"
        )
        lrows = "\n".join(f"| `{o}` |" for o in t.links) or "| - |"
        orc = self.render(
            self.ports.files.read_text(self.ROLES_DIR / "orchestrator.md"),
            {
                **common,
                "lane_rows": rows,
                "assistant_rows": arows,
                "link_rows": lrows,
                "promotion": self.promotion_text(t),
                "cwd": t.repo,
                "start_lanes": (
                    f"4. Start the lanes {t.batch} at a time: run `{t.cmd('launch')} <lane>` for the next "
                    f"{t.batch} lanes in the table, wait until each of them posts DONE on its channel, "
                    f"then start the next {t.batch}.\n5. When every lane has posted DONE, report the set to the user."
                    if t.batch
                    else "4. Wait for each lane's DONE on its first task, and report the set to the user."
                ),
            },
        )
        if landing(t):
            orc = re.sub(
                r"- `push-up` runs the gate.*?\n- A lane that needs another lane's push runs `await`; codeteam wakes it\. You do not relay pushes\.",
                (
                    self.LAND_ORC_BULLETS_V55.format(
                        land=self.land_cmd(t),
                        approval=self.LAND_ORC_APPROVAL_V55[approval_mode(t)],
                        findings=self.LAND_ORC_FINDINGS_V55[review_mode(t)],
                    )
                    if land_v55(t)
                    else self.land_orc_bullets(t)
                ).replace("\\", "\\\\"),
                orc,
                flags=re.S,
            )
            orc = orc.replace(
                f"- When every push of a feature is on `{t.exchange}`, one REQUEST to {t.guard or t.orc_name()} naming "
                "the feature and its lanes.\n",
                "",
            )
        self.ports.files.write_text(outd / "orc.md", orc)
        for n, a in t.assistants.items():
            stem = a.get("role", n).lower()
            if a.get("agent") == "docs":
                tpl = self.ROLES_DIR / "docs.md"
            else:
                tpl = (
                    land_template(self.ports, t, self.ROLES_DIR / "assistants", stem)
                    or self.ROLES_DIR / "assistants" / f"{stem}.md"
                )
                if not self.ports.files.exists(tpl):
                    tpl = self.ROLES_DIR / "assistant.md"
            tier = t.tier_of(n)
            extra = designer_landing(self, t) if landing(t) and a.get("role") == "designer" else ""
            self.ports.files.write_text(
                outd / f"{n}.md",
                self.render(
                    self.ports.files.read_text(tpl),
                    {
                        **common,
                        "name": n,
                        "job": a.get("job", ""),
                        "cwd": t.assistant_cwd(n),
                        "channel": t.assistant_channel(n),
                        "assistant_link_rows": "\n".join(
                            f"| `{o}` | `{common['link_say']} link:{o} {n} <TYPE> <TO> <text>` |"
                            for o in t.assistant_links(n)
                        )
                        or "| - | - |",
                        "branch": t.tier_branch(tier) if tier else "its own",
                    },
                )
                + extra,
            )
        for n, r in lanes.items():
            pinned = bool(r.get("ref"))
            walls = (
                f"Files under `{r['path']}`"
                if r["path"] != "."
                else "Your job, above. You share the repository with other function lanes."
            )
            if r["path"] == ".":  # whole-repo lanes are walled off from what other lanes own (zone guard)
                theirs = [
                    f"`{x}` ({o})"
                    for o, ro in team["lanes"].items()
                    if o != n
                    for x in ([ro["path"]] if ro.get("path") not in ("", ".") else []) + list(ro.get("owns") or [])
                ]
                if theirs:
                    walls += (
                        " Never edit what other lanes own: " + ", ".join(theirs) + "."
                        if len(theirs) <= 8
                        else f" Never edit what other lanes own: every other lane's folder and owned files ({len(theirs)})."
                    )
            if r.get("owns"):
                from dan.paths.lane import walls_owns

                walls = (
                    f"Files under `{r['path']}`, and these: " if r["path"] != "." else "These paths: "
                ) + walls_owns(r["owns"], t.manifest)
            if pinned:
                walls = f"Read-only checkout of `{self.lane_repo(t, r)}` at `{r['ref']}`"
            self.ports.files.write_text(
                outd / f"{n}.md",
                self.render(
                    self.ports.files.read_text(tpls[n]),
                    {
                        **common,
                        **(self.ccjin_values(r, common["ccjin"]) if self.runs_ccjin(t) else {}),
                        "lane": n,
                        "lane_path": r["path"],
                        "job": r["job"] or f"Own `{r['path']}`: its code, tests and documents.",
                        "walls": walls,
                        "guide": r["guide"],
                        "worktree": self.lane_wt(t, n, r),
                        "cwd": self.lane_cwd(t, n, r),
                        "workdir_note": (
                            f"Your session starts in `{self.lane_cwd(t, n, r)}`, a data folder outside git. "
                            f"Make code changes in your worktree `{self.lane_wt(t, n, r)}`."
                            if r.get("workdir")
                            else ""
                        ),
                        "coord": self.coord_name(n),
                        "sleep_cmd": t.cmd("sleep"),
                        "ledger": str(t.ledger(n)),
                        "coder": t.lane_class_of(n)[2],
                        "lane_branch": self.lane_branch(t, n, r),
                        "unit_wt": t.unit_wt(n, "<feature>"),
                        "branch_rows": self.branch_rows(t, f"`{t.prefix + n}` (yours)"),
                        "lane_channel": t.lane_channel(n),
                    },
                ),
            )
        for n in [*t.staff(), *lanes]:
            f = outd / ("orc.md" if n == "orc" else f"{n}.md")
            self.ports.files.write_text(f, self.ports.files.read_text(f) + self.folders_section(t, team, n))
        if t.local_only:
            note = (
                "\n## Test mode\n\nThis team is a test of codeteam. Keep all work local: "
                f"commit and merge on local branches only. `{t.base}` stands in for the "
                "default branch.\n"
            )
            for f in self.ports.files.glob(outd, "*.md"):
                self.ports.files.write_text(f, self.ports.files.read_text(f) + note)
        self.say_line(f"roles: rendered for orc, {len(t.assistants)} assistants, {len(lanes)} lanes")
        self.relink_claude(
            t, team
        )  # last: the loop's reload and `codeteam2 up` render through here, so this is where existing session and zone folders get new claude-home entries

    def retire_todo_step(self, led: Path) -> str:
        """The paragraph, after the folders table, that has the seat move its open todo.md items to its task list and
        retire the file; "" when the ledger holds no todo.md."""
        # Role text, not launch code: only the seat can judge whether todo.md's open items are on its task list, so the
        # seat does the move; roles re-render at every launch (cmd_launch), so the paragraph goes once the file has moved.
        if not self.ports.files.exists(led / "todo.md"):
            return ""
        return (
            f"\n\nOnce, at this start: put the open items of `{led / 'todo.md'}` on your task list, one task per "
            f"item with a short subject. Then `mkdir -p {led / 'retired'}` and move the file to "
            f"`{led / 'retired' / 'todo.md'}` (if that name is taken, pick a name that is free); "
            "never overwrite a file, never delete one."
        )

    @staticmethod
    def tier_recipient(t):
        """Who hears that integration or the base branch moved, or that an integrate was
        discarded: the guard, or the orchestrator when the team has none."""
        return t.guard or t.orc_name()
