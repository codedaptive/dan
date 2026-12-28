"""Disposable two-change driver reaching the moved-approval site of SPEC-promotion-client §5: <root> <out> <ccwko>."""
import sys
from pathlib import Path

from test_land_shadow_exercise import main
from test_land_shadow_exercise_binaries import Binaries
from test_land_shadow_exercise_case import Exercise

SEEN = '\t@echo "$(MAKE_VERSION) $$(command -v $(MAKE)) $@" >> @ROOT@/make-seen.log\n'
MAKEFILE = f"""land-check:
{SEEN}\t@for f in app/file lib/file; do if test -e $$f; then test -s $$f || exit 1; fi; done
\t@echo '{{"exit":0,"findings":[]}}'

zone-test-one:
{SEEN}\t@test -s $(DIR)/file && echo "zone-test-one DIR=$(DIR) CLASS=$(CLASS): $(DIR)/file checked"

clean:
{SEEN}"""


class Moved(Exercise):
    zones = ("app", "lib")
    makefile = MAKEFILE
    shadow_sites = {"land": 2, "publish": 2, "moved-approval": 1}

    def __init__(self, root: Path, out: Path, env: dict[str, str]) -> None:
        self.binaries = Binaries(root)
        super().__init__(root, out, env | self.binaries.env)

    def drive(self) -> None:
        self.setup()
        app, lib = [self.squash_approved(zone, f"EXERCISE-{number}") for number, zone in enumerate(self.zones, 1)]
        self.publish(app)
        self.require_shadow_rows({"land": 1, "publish": 1, "moved-approval": 1})
        self.publish(lib)

    def readback(self) -> None:
        super().readback()
        text = (self.out / "readback.txt").read_text(encoding="utf-8")
        missing = [zone for zone in self.zones if f"squash zone/{zone}" not in text]
        if missing:
            self.fail("readback", f"origin main log lacks the squash of {', '.join(missing)}")

    def collect(self) -> None:
        super().collect()
        report = self.binaries.report(self.env, self.shadow_rows())
        (self.out / "binaries.txt").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], Moved))
