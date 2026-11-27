import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.manifest_roles import manifest_roles


@pytest.mark.parametrize(
    ("config_with_orc_name", "expected"),
    [
        (
            {"product": "demo", "orc_name": "Demo-Orc"},
            ({"orc", "Orc-Demo", "Demo-Orc"}, set(), [Path("team-root/team/general.log")]),
        ),
    ],
)
def test_manifest_roles_selects_designers_and_orders_channel_logs(config_with_orc_name, expected):
    root = Path("team-root")
    config = {
        "product": "demo",
        "assistants": [
            {"name": "Zeta", "role": "designer", "tier": "design"},
            {"name": "Other", "role": "reviewer", "tier": "review"},
            {"name": "Alpha", "role": "designer", "external": True, "tier": "design"},
            {"name": "Middle", "role": "designer"},
        ],
    }
    assert manifest_roles(config, root) == (
        {"orc", "Orc-Demo"},
        {"Alpha", "Middle", "Zeta"},
        [
            Path("team-root/team/general.log"),
            Path("team-root/team/Alpha.log"),
            Path("team-root/team/Middle.log"),
            Path("team-root/design/Zeta/ledger/channel.log"),
        ],
    )
    assert manifest_roles({"product": "demo"}, root) == (
        {"orc", "Orc-Demo"}, set(), [Path("team-root/team/general.log")]
    )
    assert manifest_roles(config_with_orc_name, root) == expected
