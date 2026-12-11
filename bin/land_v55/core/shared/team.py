# team: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

class Team:
    """What this tool needs from a codeteam manifest: the repo, the integration branch, the zones and [land]."""

    def __init__(self, manifest, create=True):
        self.manifest = Path(manifest).expanduser().resolve()
        m = tomllib.loads(self.manifest.read_text())
        self.m = m
        self.repo = Path(os.path.expanduser(m["repo"])).resolve()
        # A lab team (mode = "lab": lanes push straight to base) lands on base itself: base is its integration.
        self.lab = m.get("mode") == "lab"
        self.integration = (m.get("land") or {}).get("integration") or (m.get("base", "main") if self.lab
                                                                       else m.get("integration", "integration"))
        self.exchange = m.get("exchange") or (self.integration if self.lab else "exchange")
        name = self.manifest.stem
        self.root = Path(os.path.expanduser(m.get("worktree_root") or f"~/devlop/team-{name}")).resolve()
        self.cfg = m.get("land", {})
        # Branch flow v5.5 is the default for a landing team: `[land] enabled = true` with no v55 key is v5.5. An
        # explicit v55 must be a TOML boolean true (false, a string or a number is v5.4); no [land] table is land off.
        self.v55 = self.cfg.get("v55", self.cfg.get("enabled") is True) is True
        self.landing = self.integration if self.lab else self.c("landing", "landing")
        self.dir = self.root / "land"
        for d in ("queue", "reviews", "wo") if create else ():
            (self.dir / d).mkdir(parents=True, exist_ok=True)
        self.zones = self._zones()

    def _zones(self):
        """zone name -> the folders it owns, relative to the repo."""
        zones = {}
        for lane in self.m.get("lanes", []):
            if "glob" in lane:
                for p in sorted(glob.glob(str(self.repo / lane["glob"]))):
                    if os.path.isdir(p):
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
            return json.loads(self.wo_file(wo).read_text())
        except FileNotFoundError:       # never there, or landed or retired since it was named (D442)
            die(f"unknown work order {wo}")

    def save_wo(self, rec):
        save_record(self.wo_file(rec["wo"]), rec)

    def notify(self, to, kind, text):
        """A message to a session (Kong, a zone's coordinator, the orchestrator). [land].notify is a command
        template with {to}, {kind} and {text}; the default is codeteam2 say. A FIX-FORWARD request's output (say
        prints the message ids) is appended to fix-forward-sent.log, so finding-drop can withdraw the messages not
        yet delivered. The subshell redirects a template with `;` or `&&` whole; the newline before `)` keeps a
        trailing `#` in the template from commenting the `)` out."""
        tmpl = self.c("notify", f"{HERE.parent / 'v2' / 'bin' / 'codeteam2'} say {shlex.quote(str(self.manifest))} "
                                "general codeteam {kind} {to} {text}")
        cmd = tmpl.format(to=shlex.quote(to), kind=kind, text=shlex.quote(text))
        if text.startswith("FIX-FORWARD "):
            cmd = f"( {cmd}\n) >> {shlex.quote(str(self.dir / 'fix-forward-sent.log'))}"
        spawn(cmd)

    def log(self, row):
        with open(self.dir / "landed.log", "a") as f:
            f.write(json.dumps(row) + "\n")
