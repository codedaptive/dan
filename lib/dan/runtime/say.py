from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from dan.paths.env_name import env_name

from .resources import Resources
from .link_log import link_log
from .team import Team


class Say(Resources):
    @staticmethod
    def chan_key(t, team, path: Path) -> str:
        """The channel a record log belongs to."""
        if path == t.general:
            return "general"
        for n in team["lanes"]:
            if path == t.lane_channel(n):
                return f"lane:{n}"
        for a in t.assistants:
            if path == t.assistant_channel(a):
                return f"assistant:{a}"
            for o in t.assistant_links(a):
                if path == t.assistant_link_channel(a, o):
                    return f"alink:{a}:{o}"
        for o in t.links:
            if path == t.link_channel(o):
                return f"link:{o}"
        return "other"

    def cmd_say(self, t: Team, args):

        kind = args.type.upper()
        if kind == self.REPORT_TYPE:
            self._say_report(t, args)
            return
        if self.ports.route_away(str(t.manifest), str(self.TOOL_DIR / "bin" / "codeteam"), self.ports.arguments()):
            return
        if kind not in self.MESSAGE_TYPES:
            sys.exit(f"type must be one of {', '.join(self.MESSAGE_TYPES)}")
        team = self.load_team(t)
        c = args.channel
        if c == "general":
            ch = t.general
        elif c in team["lanes"]:
            ch = t.lane_channel(c)
        elif c in t.assistants:
            ch = t.assistant_channel(c)
        elif c.startswith("link:") and c[5:] in t.assistant_links(args.sender):
            ch = t.assistant_link_channel(args.sender, c[5:])
        elif c.startswith("link:") and c[5:] in t.links:
            ch = t.link_channel(c[5:])
        else:
            sys.exit(
                f"channel must be 'general', an assistant ({', '.join(t.assistants)}), "
                f"a lane, or link:<team> ({', '.join(t.links) or 'no links'})"
            )
        if c.startswith("link:"):
            self.forward_link(t, args, kind, " ".join(args.text).replace("\n", " "), ch)
            return
        print(
            self.post(t, ch, args.sender, kind, args.to, " ".join(args.text).replace("\n", " ")),
            end="",
            file=self.ports.stdout(),
        )

    def _say_report(self, t: Team, args):
        if args.channel != self.REPORT_CHANNEL:
            sys.exit(f"{self.REPORT_TYPE} is accepted only on the {self.REPORT_CHANNEL} channel")
        r = self.ports.run(
            [
                str(self.TOOL_DIR / "v2" / "bin" / "codeteam2"),
                "say",
                str(t.manifest),
                self.REPORT_CHANNEL,
                args.sender,
                self.REPORT_TYPE,
                args.to,
                " ".join(args.text),
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            sys.exit((r.stderr or r.stdout).strip())
        print(r.stdout, end="", file=self.ports.stdout())

    def deliver(self, t, team, chan, sender, kind, to, text):
        """Copy a message into the inbox of each session it concerns.
        general: the orchestrator always; for TO=all, every staff session and
        assistant (held: it does not wake them); else the sessions named in TO.
        lane:/assistant: channels: the owner, the orchestrator and the sessions
        named in TO. Links: the other side only. Names in TO and the sender match
        without regard to case. Never the sender."""
        msg = {
            "time": f"{self.local_now():%Y-%m-%d %H:%M}",
            "team": t.product,
            "chan": chan,
            "from": sender,
            "type": kind,
            "to": to,
            "text": text,
        }
        boxes = set()
        keys = set()
        named = {k for w in to.split(",") if (k := self.session_of(t, team, w))}
        if chan == "general":
            keys.add("orc")
            keys |= set(t.staff()) | set(t.assistants) if to.strip() == "all" else named
        elif chan.startswith("lane:"):
            keys |= {"orc", chan[5:]} | named
        elif chan.startswith("assistant:"):
            keys |= {"orc", chan[10:]} | named
        elif chan.startswith("link:") or chan.startswith("alink:"):
            other = chan.split(":")[-1]
            box = self.peer_inbox(t, other)
            if box:
                boxes.add(box)
        keys.discard(self.session_of(t, team, sender))
        boxes |= {t.inbox(k) for k in keys}
        for b in boxes:
            self.drop(b, msg)

    def drop(self, box: Path, msg: dict):
        """One message, one file; written aside and renamed in, so a reader never
        sees half a message."""
        self.ports.files.ensure_folder(box)
        name = f"{self.ports.clock.now_ns()}-{self.ports.pid()}-{msg['from']}".replace("/", "_").replace(" ", "_")
        tmp = box / f"{name}.tmp"
        self.ports.files.write_text(tmp, json.dumps(msg))
        self.ports.files.move_atomic(tmp, box / f"{name}.json")

    def _peer_manifest(self, t, other):
        """The other team's manifest: a sibling manifest whose product is `other`, else the tool's teams/<other>.toml."""
        for m in sorted(self.ports.files.glob(t.manifest.parent, "*.toml")):
            if m == t.manifest:
                continue
            try:
                o = self.Team(m)
            except SystemExit:
                continue
            if o.product == other:
                return m
        fallback = self.TOOL_DIR / "teams" / f"{other}.toml"
        if self.ports.files.exists(fallback):
            return fallback
        sys.exit(
            f"link:{other}: no manifest for team {other} beside {t.manifest} or in "
            f"{self.TOOL_DIR / 'teams'}; nothing was sent"
        )

    def _run_loop(self, other, argv):
        r = self.ports.run(
            [str(self.TOOL_DIR / "v2" / "bin" / "codeteam2"), *argv],
            capture_output=True,
            text=True,
            env={k: v for k, v in self.ports.env.items() if k != env_name("CODETEAM_SESSION")},
        )
        if r.returncode != 0:
            sys.exit(f"link:{other}: codeteam2 say failed: {(r.stderr or r.stdout).strip()}")
        return r.stdout

    def forward_link(self, t, a, kind, text, channel_path: Path):
        """Send a link:<team> message from cmd_say's args `a` to the other team and print what was posted."""
        other = a.channel[5:]
        if other not in t.assistant_links(a.sender):
            print(
                self._run_loop(other, ["say", str(t.manifest), a.channel, a.sender, kind, a.to, text]),
                end="",
                file=self.ports.stdout(),
            )
            return
        out = self._run_loop(
            other,
            [
                "say",
                str(self._peer_manifest(t, other)),
                "general",
                a.sender,
                kind,
                "orc",
                f"[from team {t.product}] {text}",
            ],
        )
        if re.search(r"^[\d-]+ [\d:]+ \| queued for \S+ \|", out or "", re.M):
            print(out, end="", file=self.ports.stdout())
            return
        print(
            link_log(self.ports.files, self.ports.clock, channel_path, a.sender, kind, a.to, text),
            end="",
            file=self.ports.stdout(),
        )

    def peer_inbox(self, t, other):
        """The inbox of another team's orchestrator, or of another team's external
        assistant, found among the manifests beside this one."""
        for m in sorted(self.ports.files.glob(t.manifest.parent, "*.toml")):
            if m == t.manifest:
                continue
            try:
                o = self.Team(m)
            except SystemExit:
                continue
            if o.product == other:
                return o.inbox("orc")
            if other in o.assistants:  # an external assistant, or one with its own home
                return o.inbox(other)
        return None

    def post(self, t, channel_path: Path, sender, kind, to, text):
        """Record the message in the channel's log (the team's record) and deliver
        it to the inboxes of the sessions it concerns."""
        line = link_log(self.ports.files, self.ports.clock, channel_path, sender, kind, to, text)
        team = self.load_json(t.team_file, None)
        if team:
            self.deliver(t, team, self.chan_key(t, team, channel_path), sender, kind, to, text)
        return line

    @staticmethod
    def session_of(t, team, word):
        """The session a name refers to: "orc", a lane key or an assistant key, spelled
        as the team spells it, so t.inbox of it is the real inbox. Names match without
        regard to case. None when the name is no session."""
        w = word.strip().lower()
        if w in ("orc", t.orc_name().lower()):
            return "orc"
        lanes = {k.lower(): k for k in team["lanes"]}
        if w in lanes:
            return lanes[w]
        if w.startswith("coord-") and w[6:] in lanes:
            return lanes[w[6:]]
        return {k.lower(): k for k in t.assistants}.get(w)
