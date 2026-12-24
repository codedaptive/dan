import re
from collections import Counter
from pathlib import Path


def test_zone_mk_env_names():
    text = (Path(__file__).resolve().parents[3] / "zone" / "zone.mk").read_text()
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    old_uses = {
        "CODETEAM_HOME": 2,
        "CODETEAM_ZONE": 3,
        "CODETEAM_EXCHANGE": 1,
        "CODETEAM_SWT": 1,
        "CODETEAM_OWNS": 2,
        "CODETEAM_KINDS_BY_NAME": 2,
        "CODETEAM_RIT_SELECTOR": 4,
        "CODETEAM_TEST_GROUP": 7,
        "CODETEAM_MANIFEST": 4,
    }
    assert Counter(re.findall(r"\bCODETEAM_\w+", code)) == old_uses
    assert "CCDAN_" not in text
