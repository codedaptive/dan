"""A disposable request folder backed by in-memory Git, Jin and the zone file store."""
from dataclasses import replace

from dan.fakes.ccjin import Check
from dan.model.process import Result
from dan.testing.zone import Checkout

LEVELS = {"pkg-type": "unit", "pkg-test": "unit", "pkg-zone": "zone", "pkg-validation": "validation"}
OWNED = {"typecheck": "unit", "zonetool-unit": "unit", "zonetool-zone": "zone",
         "zonetool-integration": "integration", "zonetool-validation": "validation", "outside-unit": "unit"}


class ReceiptTeam:
    def __init__(self, ports):
        self.ports = ports
        template = ports.root / "template"
        ports.git.init(str(template))
        self.source = Checkout(replace(ports, cwd=template), {
            "jin.toml": "# team root\n",
            "pkg/jin.toml": "".join(f'[[check]]\nid = "{name}"\nlevel = "{level}"\n' for name, level in LEVELS.items()),
            "pkg/mod.py": "value = 1\n",
            "pkg/tests/test_mod.py": "from mod import value\ndef test_value(): assert value == 1\n",
        })
        for key, value in (("maintenance.auto", "false"), ("maintenance.autoDetach", "false"),
                           ("gc.auto", "0"), ("gc.autoDetach", "false")):
            ports.git.set_config(str(template), key, value)

    def __call__(self, lane='[[lanes]]\nname = "pkg"\npath = "pkg"\n'):
        p = self.ports
        p.cwd = p.root / "wo/team"
        p.git.init(str(p.cwd))
        # Only copy tracked source. Template locks, indices and receipts belong to the source.
        repo = Checkout(p, {name: self.source.read(name) for name in p.git.files(self.source.repo)})
        manifest = p.root / "team.toml"
        p.files.write_atomic(manifest, '[land]\nroot_files = ["jin.toml"]\n' + lane)
        p.env = dict(CODETEAM_MANIFEST=str(manifest), CODETEAM_TEST_GROUP="unit", CODETEAM_ZONE="pkg",
                     CODETEAM_LEDGER_ROOT=str(p.root), CODETEAM_QUEUE_DIR=str(p.root / "queue"))
        p.jin.files = p.git.working(repo.repo).files

        def valid(files):
            return b"value = 1" in files["pkg/mod.py"]

        def parses(files):
            try:
                compile(files["pkg/mod.py"], "mod.py", "exec")
            except SyntaxError:
                return False
            return True

        for name, level in (OWNED if "zonetool" in lane else LEVELS).items():
            command = name in ("typecheck", "pkg-type")
            p.jin.declared[name] = Check(("pkg",), parses if command else valid, level,
                                         "command" if command else "test", "" if command else "pytest")
        inner = ("env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1", "/opt/homebrew/bin/python3",
                 str(p.root / "bin/zone-tool"), "test-one", "pkg")
        p.jin.commands[inner] = Check(("pkg",), valid)
        p.jin.commands[(*inner[:3], "true")] = Check(("pkg",), lambda files: bool(files))

        def shell(call):
            assert call.argv[:2] == ("sh", "-c") and call.argv[2].startswith("touch ran")
            repo.write("ran", "")
            return 0, Result(7 if "exit 7" in call.argv[2] else 0)

        p.proc.programs["sh"] = shell
        return repo


def make_manifest(jin, manifest_style):
    """The owns lane used on each side of zone.mk's job submission boundary."""
    root_files = '[\n  "jin.toml",\n]' if manifest_style == "multiline" else ('["jin.toml"]' if jin else '[]')
    return (('# jin.toml\n' if manifest_style == "comment" else '') + '[land]\nroot_files = ' + root_files +
            '\n[[lanes]]\nname = "zonetool"\npath = "."\nowns = ["zone"]\n'
            'jin_checks = { unit = ["u-one"], zone = ["z-one"], validation = ["v-one", "v-two"] }\n')
