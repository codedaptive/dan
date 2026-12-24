import errno
import json
import os
import re
import shlex
from pathlib import Path

from dan.landing.shared.commands import die, spawn
from dan.manifest import reader
from dan.model.errors import FileError, TextError
from dan.paths.new_stored_names import NEW_STORED
from dan.ports.files import Files
from dan.ports.landing import LandingPorts


# The punctuation that may follow a `Request: <wo>` token in prose, stripped from it.
_TRAILING = ".,;:)"


def request_names(body: str) -> list[str]:
    """One commit message's names: its Wuji-Request values without rwt-, else its Request: tokens."""
    trailers = [
        line.removeprefix("Wuji-Request:").strip().removeprefix("rwt-")
        for line in body.splitlines()
        if line.startswith("Wuji-Request:")
    ]
    return trailers or [token.rstrip(_TRAILING) for token in re.findall(r"Request:[ \t]*(\S+)", body)]


def read_record(files: Files, path: Path, missing):
    """Read a JSON record, using the default only when the file is absent."""
    try:
        return json.loads(files.read_text(path))
    except FileError as error:
        if error.errno != errno.ENOENT:
            raise
        return missing


def save_record(ports: LandingPorts, path: Path, record: dict | list) -> None:
    """Write a JSON record whole (D440, D442): to a temporary file of this writer's own beside it, flushed to disk, then moved into place, so a reader finds
    the old record or the new one. A write that fails removes its temporary file and raises."""
    ports.files.write_atomic(path, json.dumps(record, indent=1) + "\n", durable=True)


def open_records(ports: LandingPorts, team) -> list[tuple[Path, dict]]:
    """Each open work order's record file and record (not .landed or .retired). A record a concurrent retire or land
    removed between the listing and the read, or one that does not parse, is skipped (codeteam-jj S-12, D442;
    mortar #4234's crash was one)."""
    found = []
    for path in sorted(ports.files.glob(team.dir / "wo", "*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            found.append((path, json.loads(ports.files.read_text(path))))
        except FileError as error:
            if error.errno != errno.ENOENT:
                raise
        except ValueError:
            continue
    return found


def team_type(ports: LandingPorts):
    """Bind record methods once per entry, including methods borrowed by older team views."""

    class Team:
        """What this tool needs from a codeteam manifest: the repo, the integration branch, the zones and [land]."""

        def __init__(self, manifest, create=True):
            self.manifest = Path(ports.files.realpath(ports.files.expanduser(str(manifest), strict=True)))
            try:
                m = reader.loads(ports.files.read_text(self.manifest))
            except (FileError, TextError) as error:
                # Restart notices include the original exception class and message.
                if isinstance(error.__cause__, (OSError, UnicodeDecodeError)):
                    raise error.__cause__ from None
                raise
            self.m = m
            self.repo = Path(ports.files.realpath(ports.files.expanduser(m["repo"])))
            # A lab team (mode = "lab": lanes push straight to base) lands on base itself: base is its integration.
            self.lab = m.get("mode") == "lab"
            self.integration = (m.get("land") or {}).get("integration") or (
                m.get("base", "main") if self.lab else m.get("integration", "integration")
            )
            self.exchange = m.get("exchange") or (self.integration if self.lab else "exchange")
            self.root = Path(ports.files.realpath(ports.files.expanduser(reader.landing_root(m, self.manifest.stem))))
            self.cfg = m.get("land", {})
            # Branch flow v5.5 is the default for a landing team: `[land] enabled = true` with no v55 key is v5.5. An
            # explicit v55 must be a TOML boolean true (false, a string or a number is v5.4); no [land] table is land off.
            self.v55 = self.cfg.get("v55", self.cfg.get("enabled") is True) is True
            self.landing = self.integration if self.lab else self.c("landing", "landing")
            self.dir = self.root / "land"
            for d in ("queue", "reviews", "wo") if create else ():
                ports.files.ensure_folder(self.dir / d)
            self.zones = self._zones()

        def _zones(self):
            """zone name -> the folders it owns, relative to the repo."""
            zones = {}
            for lane in self.m.get("lanes", []):
                if "glob" in lane:
                    for p in sorted(ports.files.glob(str(self.repo / lane["glob"]))):
                        if ports.files.is_dir(p):
                            zones[os.path.basename(p)] = [os.path.relpath(p, self.repo)]
                    continue
                path = lane.get("path", ".").strip("/") or "."
                name = lane.get("name") or os.path.basename(path)
                owns = [o.strip("/") for o in lane.get("owns", [])]
                # a path lane's owns are its zone too (forge v2: harness owns Packages/AnvilKit, learning owns lab)
                zones[name] = owns if path == "." and owns else [path] + [o for o in owns if o != path]
            return zones

        def c(self, key, default):
            return self.cfg.get(key, default)

        def wo_file(self, wo):
            return self.dir / "wo" / f"{wo}.json"

        def wo(self, wo):
            try:
                return json.loads(ports.files.read_text(self.wo_file(wo)))
            except FileError as error:
                if error.errno != errno.ENOENT:
                    raise  # never there, or landed or retired since it was named (D442)
                die(ports, f"unknown work order {wo}")

        def save_wo(self, rec):
            save_record(ports, self.wo_file(rec["wo"]), rec)

        def notify(self, to, kind, text):
            """A message to a session (Kong, a zone's coordinator, the orchestrator). [land].notify is a command
            template with {to}, {kind} and {text}; the default is codeteam2 say. A FIX-FORWARD request's output (say
            prints the message ids) is appended to fix-forward-sent.log, so finding-drop can withdraw the messages not
            yet delivered. The subshell redirects a template with `;` or `&&` whole; the newline before `)` keeps a
            trailing `#` in the template from commenting the `)` out."""
            tmpl = self.c(
                "notify",
                f"{ports.here.parent / 'v2' / 'bin' / 'codeteam2'} say {shlex.quote(str(self.manifest))} "
                f"general {NEW_STORED.sender} {{kind}} {{to}} {{text}}",
            )
            cmd = tmpl.format(to=shlex.quote(to), kind=kind, text=shlex.quote(text))
            if text.startswith("FIX-FORWARD "):
                cmd = f"( {cmd}\n) >> {shlex.quote(str(self.dir / 'fix-forward-sent.log'))}"
            spawn(ports, cmd)

        def log(self, row):
            ports.files.append(self.dir / "landed.log", json.dumps(row) + "\n")

    return Team
