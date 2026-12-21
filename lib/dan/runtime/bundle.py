from __future__ import annotations

import json
from pathlib import Path

from .memory_plugin_installed import memory_plugin_installed
from .resources import Resources
from dan.ports.files import is_file


class Bundle(Resources):
    def bundle_settings(self, t, bundle, dst):
        """Merges the bundle's hooks/settings.json into dst/settings.json: its env values set, and each hook (with the
        guard hooks unless the manifest's zone_guard is false) added unless a group under that event with the same matcher
        already runs the script, the match generate.py's ensure_hooks makes."""
        files = self.ports.files
        spec = json.loads(files.read_text(bundle / "hooks" / "settings.json"))
        path = dst / "settings.json"
        exists = files.exists(path)
        settings = json.loads(files.read_text(path)) if exists else {}
        env = settings.get("env", {})
        settings["env"] = env | spec.get("env", {})
        changed = settings["env"] != env
        hooks = settings.setdefault("hooks", {})
        entries = spec.get("hooks", []) + (spec.get("guard_hooks", []) if t.m.get("zone_guard", True) else [])
        scripts = self.TOOL_DIR / "share" / "claude-hooks"
        for entry in entries:
            groups = hooks.setdefault(entry["event"], [])
            matcher, script = entry["matcher"], entry["script"]
            if any(
                script in h.get("command", "") and g.get("matcher") == matcher
                for g in groups
                for h in g.get("hooks", [])
            ):
                continue
            command = {
                "type": "command",
                "command": f"{self.ports.python} {scripts}/{script}",
                "timeout": entry["timeout"],
            }
            groups.append({**({"matcher": matcher} if matcher is not None else {}), "hooks": [command]})
            changed = True
        if not changed:
            return
        if exists:
            archive = dst.parent / "claude-archive"
            files.ensure_folder(archive)
            files.copy_metadata_and_bytes(path, archive / f"settings.json.before-hooks-{self.local_now():%Y-%m-%dT%H%M%S}")
        files.write_text(path, json.dumps(settings, indent=2) + "\n")

    @staticmethod
    def _zone_name(spec):
        if spec.get("name"):
            return spec["name"]
        if spec.get("path"):
            return Path(spec["path"]).name
        return spec.get("glob", "")

    def fill_rule_template(self, t, text):
        """The bundle's rule text with this team's {{team}}, {{repo}}, {{base_branch}}, {{checkout}} and {{zones}}."""
        zones = ", ".join(f"`{self._zone_name(spec)}`" for spec in t.lane_specs) or "none yet"
        values = {
            "team": t.product,
            "repo": t.repo_name,
            "base_branch": t.base,
            "checkout": str(t.repo),
            "zones": zones,
        }
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", value)
        return text

    @staticmethod
    def _named(paths):
        return {p.name: p for p in paths}

    def _sources(self, bundle):
        skills = self._named(p for p in self.children(bundle / "skills") if self.ports.files.is_dir(p))
        if not memory_plugin_installed(self.ports.files, self.expand("~")):
            skills.pop("memory", None)
        commands = bundle / "commands"
        return {
            "agents": self._named(sorted(self.ports.files.glob(bundle / "agents", "*.md"))),
            "skills": skills,
            "rules": self._named(self.ports.files.glob(bundle / "rules", "*.md")),
            "commands": self._named(self.children(commands)) if self.ports.files.is_dir(commands) else {},
        }

    def install_bundle(self, t, bundle, dst):
        """Installs the agents bundle into the claude home dst, the way generate.py's install does: catalog.json lists
        what the last install placed, so a re-run replaces or removes only recorded names, and the record is written last
        (temp file, then os.replace) so an interrupted install leaves the old one."""
        record = dst / "catalog.json"
        old = json.loads(self.ports.files.read_text(record))["files"] if self.ports.files.exists(record) else {}
        files = {}
        for folder, sources in self._sources(bundle).items():
            fill = (lambda text: self.fill_rule_template(t, text)) if folder == "rules" else None
            files[folder] = self.sync_bundle_folder(sources, dst / folder, old.get(folder, []), fill)
        self.ports.mkdir(dst / "hooks", exist_ok=True)
        self.ports.files.copy_metadata_and_bytes(
            bundle / "hooks" / "effort-ladders.json", dst / "hooks" / "effort-ladders.json"
        )
        files["hooks"] = ["effort-ladders.json"]
        self.bundle_settings(t, bundle, dst)
        manifest = bundle / "manifest.json"
        commit = (
            json.loads(self.ports.files.read_text(manifest)).get("catalog_commit")
            if self.ports.files.exists(manifest)
            else None
        )
        tmp = dst / "catalog.json.tmp"
        self.ports.files.write_text(
            tmp,
            json.dumps(
                {
                    "product": t.product,
                    "catalog_commit": commit,
                    "installed_at": self.local_now().isoformat(timespec="seconds"),
                    "files": files,
                },
                indent=2,
            )
            + "\n",
        )
        self.ports.files.move_atomic(tmp, record)
        self.say_line(f"claude home: installed {bundle}")

    def seed_claude_home(self, t):
        dst = t.home / "claude"
        bundle = self.TOOL_DIR / "agents-bundle"
        # Without a claude_source the bundle is the claude home's source; a home without catalog.json is not one the bundle
        # installed, so it is kept as it is.
        if not t.claude_source and self.ports.files.is_dir(bundle):
            if self.ports.files.exists(dst) and not is_file(self.ports.files, dst / "catalog.json"):
                self.say_line("claude home: kept")
                return
            self.ports.files.ensure_folder(dst)
            self.install_bundle(t, bundle, dst)
            return
        if self.ports.files.exists(dst):
            self.say_line("claude home: kept")
            return
        self.ports.mkdir(dst, parents=True)
        if not t.claude_source or not self.ports.files.exists(t.claude_source):
            self.warn("no claude_source; claude home starts empty")
            return
        for e in self.CLAUDE_ENTRIES:
            src = t.claude_source / e
            if self.ports.files.is_dir(src):
                self.ports.copy_tree(src, dst / e, symlinks=False)
            elif is_file(self.ports.files, src):
                self.ports.files.copy_metadata_and_bytes(src, dst / e)
        self.say_line(f"claude home: seeded from {t.claude_source}")

    def _remove(self, path):
        if self.ports.files.is_dir(path) and not self.ports.files.is_link(path):
            self.ports.remove_tree(path)
        elif self.ports.files.exists(path) or self.ports.files.is_link(path):
            self.ports.files.remove(path)

    def _place(self, src, path, fill):
        files = self.ports.files
        if files.is_dir(src):
            self._remove(path)
            self.ports.copy_tree(src, path)
            return
        text = fill(files.read_text(src)) if fill else None
        tmp = path.with_name(f".{path.name}.installing")
        self._remove(tmp)
        if text is not None:
            files.write_text(tmp, text)
        else:
            files.copy_metadata_and_bytes(src, tmp)
        if files.is_link(path):
            files.remove(path)
        elif files.is_dir(path):
            self.ports.remove_tree(path)
        files.move_atomic(tmp, path)

    def sync_bundle_folder(self, sources, folder, old, fill=None):
        """Brings folder to sources (name -> bundle path), touching only names on the old record or in sources, as
        generate.py's sync_folder does: a recorded name is replaced, or removed when the bundle no longer has it; an
        existing name off the record is kept and reported, not installed. fill rewrites a file's text as it is placed.
        Returns the names placed, sorted."""
        files = self.ports.files
        files.ensure_folder(folder)
        placed = []
        for name in sorted(set(old) | set(sources)):
            path = folder / name
            if name not in sources:
                self._remove(path)
                continue
            if name not in old and (files.is_link(path) or files.exists(path)):
                self.warn(f"{path} is not on the record: kept, not installed")
                continue
            self._place(sources[name], path, fill)
            placed.append(name)
        return placed
