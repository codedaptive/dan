"""One linked request, its zone branch and a working tree shared by hook events."""
import json
from pathlib import Path

from dan.fakes.ccjin import Check, FakeReceiptJin
from dan.testing.hooks import hook_inputs


class Request:
    def __init__(self):
        self.home = Path("/home")
        self.team = self.home / "devlop/team-x"
        self.repo = str(self.team / "repo")
        self.root = self.team / "wo/zone/request-one"
        self.work = str(self.root)
        self.manifest = self.team / "team.toml"
        self.env = dict(HOME=str(self.home), CODETEAM_HOME="/home/devlop/codeteam",
                        CODETEAM_SWT=str(self.team / "workcrews/zone/swt"), CODETEAM_SESSION="zone",
                        CODETEAM_ZONE="zone", CODETEAM_OWNS="zone", CODETEAM_MANIFEST=str(self.manifest))
        self.ports = hook_inputs(self.env)["ports"]
        self.files = self.ports.files
        self.git = self.ports.git
        self.jin = FakeReceiptJin(self.ports.clock, {
            "a-check": Check(("zone",), lambda inputs: "zone/schema.json" in inputs)})
        self.git.init(self.repo)
        self.git.working(self.repo).branch = "refs/heads/zone/zone"
        self.git.working(self.repo).files.update({
            "zone/schema.json": b"base\n", "other/Generated.swift": b"base\n", "other/tracked.txt": b"base\n"})
        self.base = self.commit(self.repo, "base")
        self.git.add_worktree(self.repo, self.work, "zone/zone", branch="request/request-one")
        self.record = self.link(self.root, "request")
        self.put(self.manifest, 'product = "codeteam"\n[land]\nhistory = "ccwuji"\n'
                 'root_files = ["jin.toml", "validation"]\n'
                 'generated = { "other/Generated.swift" = ["zone/*.json"] }\n'
                 '[[lanes]]\nname = "zone"\npath = "zone"\n')

    def link(self, folder, kind):
        gd = Path(self.git.git_dir(str(folder)))
        self.put(folder / ".git", f"gitdir: {gd}\n")
        for rel, data in self.git.working(str(folder)).files.items():
            self.put(folder / rel, data)
        record = gd / "wuji-folder.json"
        self.put(record, json.dumps(dict(kind=kind, zone="zone", base=self.base, request=folder.name,
                                         work_order_paths=[], needed_paths=[], parent="zone/zone")))
        return record

    def put(self, path, data):
        self.files.ensure_folder(path.parent)
        self.files.write(path, data)

    def change(self, rel, data, folder=None):
        folder = folder or self.root
        self.put(folder / rel, data)
        self.git.working(str(folder)).files[rel] = self.files.read_bytes(folder / rel)

    def commit(self, repo, message):
        self.git.stage(repo)
        return self.git.commit(repo, message)

    def receipt(self):
        self.jin.files = self.git.working(self.work).files.copy()
        row, = self.jin.run_checks(self.root, ("a-check",))["checks"]
        stem = row["receipt"]
        folder = "validation/jin/a-check/"
        self.change(folder + stem + ".json", json.dumps({"tests": {"list": stem}}))
        self.change(folder + f"tests-{stem}.txt", "a-check\n")
        return self.root / folder / (stem + ".json")
