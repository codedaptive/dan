from __future__ import annotations

import re
import sys
from pathlib import Path

from dan.manifest.landing import landing
from dan.paths.handoff_path import handoff_path
from dan.paths.program_name import program_name
from dan.runtime.api_resume.settings import CHECK_PREFIXES, SCRATCH_AGE_HOURS
from dan.runtime.assistant_template import assistant_template
from dan.runtime.codex_helper_text import codex_helper_text
from dan.runtime.policy import approval_mode, review_mode
from dan.runtime.roles_landing import designer_landing, land_template
from dan.runtime.write_role import write_role

from .resources import Resources


class Roles(Resources):
    from dan.runtime.roles_landing import land_cmd

    COLD_START_RECOVERY = (
        "\n## Cold-start recovery\n\n"
        "This applies when you start cold: after a clear, a compaction, an idle end or a restart. An ordinary resume "
        "with your context intact is not a cold start. A new seat with no prior state starts normally.\n\n"
        "Before you act on any mail, read in this order:\n\n"
        "1. This role file, your mission or current milestone, and your handoff, `{handoff}`, if one is available. "
        "Only when that file is absent, read the legacy `handoff.md` directly in your own ledger instead. The legacy "
        "file is read-only: never write or delete it, and write every handoff only to the `reports/` path just named.\n"
        "2. Your MOOT history: your journal, your last handoff memory and the facts for your open subjects.\n"
        "3. Only when MOOT recall is incomplete or fails: an authorized previous local transcript of "
        "this same seat in this same team, if one exists. Never read another seat's or another team's.\n\n"
        "Then check what you recovered against what is true now: the current instructions in your channel, the "
        "repository, the landing records, your open folders and the agents still running. Where they differ, go by "
        "the newer and say what differed in your first message.\n\n"
        "A hold, a freeze or a pending answer stays in force until whoever set it lifts it. When the records show an "
        "action as done, read its result; do not do it again. Preserve the work already in progress.\n"
    )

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
        """The docs seat's model: the manifest's `[land] docs_model`, else claude-haiku-5-5 (SPEC v5.5 §26 step 2)."""
        return (t.m.get("land") or {}).get("docs_model") or "claude-haiku-5-5"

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
                    f"`{t.base if self.lab_lands(t) else t.integration}` by {program_name('codeteam')} when a lead "
                    "starts. When a request joins, the landing tool runs `make clean` in its folder (build output "
                    "only, never Ting's index; land is still building this step) and removes it; nobody runs a clean "
                    "target or removes it by hand. So it holds only the request's code and tests. "
                    f"Notes, plans and hand-backs go in `{led}/notes/<wo>/`.",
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
        kept = [f"`{prefix}*`" for prefix in CHECK_PREFIXES]
        steps += [
            f"Empty `{sp}` of what no running process uses; never remove a {', '.join(kept[:-1])} or {kept[-1]} "
            "folder, which a landing check reads while it runs. The sweep does the same: it empties the whole "
            "scratchpad of a session that is asleep and, for a running one, entries untouched for "
            f"{SCRATCH_AGE_HOURS} h, and it keeps every such entry.",
            "Move finished items in `issues.md` under `## Closed`, with the date, and mark done tasks "
            "completed on your task list.",
        ]
        steps_txt = "\n".join(f"{i}. {x}" for i, x in enumerate(steps, 1))
        return (
            "\n## Your folders\n\nWork only in these folders.\n\n| Folder | Use |\n|---|---|\n"
            f"{table}\n\n## Housekeeping\n\nAfter each {'landing' if landing(t) else 'push-up'} or finished job, "
            f"no message about it:\n\n{steps_txt}\n"
        )

    def lab_lands(self, t) -> bool:
        return landing(t) and t.lab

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

    def _lane_template(self, t, n, r):
        """Resolve the lane template or refuse a missing template or invalid Jin configuration."""
        if landing(t) and not r.get("ref"):
            tpl = land_template(self.ports, t, self.ROLES_DIR, "zone")
            if tpl is None:
                sys.exit(f"lane '{n}': no role template {self.ROLES_DIR / 'zone-v55.md'}")
            return tpl
        tpl = self.ROLES_DIR / ("lane-owner.md" if r["role"] == "owner" else f"{r['role']}.md")
        if not self.ports.files.exists(tpl):
            sys.exit(f"lane '{n}': no role template {tpl}")
        return tpl

    def render_roles(self, t, team):
        self.sync_lanes(t, team)
        lanes = team["lanes"]
        tpls = {n: self._lane_template(t, n, r) for n, r in lanes.items()}
        outd = t.home / "roles"
        self.ports.files.ensure_folder(outd)

        common = self.common_values(t)
        shared, *duties = self.ports.files.read_text(self.ROLES_DIR / "delivery-ownership.md").split("\n- **")
        ownership = {d.partition("**")[0].lower(): f"\n{shared.rstrip()}\n\n- **{d.rstrip()}\n" for d in duties}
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
                r"- `push-up` runs the gate.*?\n- A lane that needs another lane's push runs `await`; the loop wakes it\. You do not relay pushes\.",
                self.LAND_ORC_BULLETS_V55.format(
                    land=self.land_cmd(t),
                    lander=common["lander"],
                    approval=self.LAND_ORC_APPROVAL_V55[approval_mode(t)].format_map(common),
                    findings=self.LAND_ORC_FINDINGS_V55[review_mode(t)].format_map(common),
                ).replace("\\", "\\\\"),
                orc,
                flags=re.S,
            )
            orc = orc.replace(
                f"- When every push of a feature is on `{t.exchange}`, one REQUEST to {t.guard or t.orc_name()} naming "
                "the feature and its lanes.\n",
                "",
            )
        write_role(self.ports.files, outd, "orc", orc + ownership["orc"] + codex_helper_text(t.m, "orc"))
        for n, a in t.assistants.items():
            tpl = assistant_template(self.ports, self.ROLES_DIR, t, n, a)
            tier = t.tier_of(n)
            extra = designer_landing(self, t) if landing(t) and a.get("role") == "designer" else ""
            identity = re.sub(r"-(v55-scripted|v55|land)$", "", tpl.stem)
            duty = ownership[identity] if identity in ("director", "designer", "backporter") else ""
            write_role(
                self.ports.files,
                outd,
                n,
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
                + extra
                + duty
                + codex_helper_text(t.m, n),
            )
        for n, r in lanes.items():
            pinned = bool(r.get("ref"))
            walls = (
                f"Files under `{r['path']}`"
                if r["path"] != "."
                else "Your job, above. You share the repository with other function lanes."
            )
            if r["path"] == ".":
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
            write_role(
                self.ports.files,
                outd,
                n,
                self.render(
                    self.ports.files.read_text(tpls[n]),
                    {
                        **common,
                        **self.ccjin_values(t, r, common["ccjin"]),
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
                )
                + codex_helper_text(t.m, n),
            )
        for n in [*t.staff(), *lanes]:
            f = outd / ("orc.md" if n == "orc" else f"{n}.md")
            self.ports.files.write_text(
                f,
                self.ports.files.read_text(f)
                + self.folders_section(t, team, n)
                + self.COLD_START_RECOVERY.format(handoff=handoff_path(t.ledger(n))),
            )
        if t.local_only:
            note = (
                f"\n## Test mode\n\nThis team is a test of {program_name('codeteam')}. Keep all work local: "
                f"commit and merge on local branches only. `{t.base}` stands in for the "
                "default branch.\n"
            )
            for f in self.ports.files.glob(outd, "*.md"):
                self.ports.files.write_text(f, self.ports.files.read_text(f) + note)
        self.say_line(f"roles: rendered for orc, {len(t.assistants)} assistants, {len(lanes)} lanes")
        self.relink_claude(
            t, team
        )

    @staticmethod
    def tier_recipient(t):
        """Who hears that integration or the base branch moved, or that an integrate was
        discarded: the guard, or the orchestrator when the team has none."""
        return t.guard or t.orc_name()
