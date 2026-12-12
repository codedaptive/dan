import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.manifest_roles import manifest_roles


@pytest.mark.parametrize(
    ("config", "expected_orcs"),
    [
        ({"product": "demo"}, {"orc", "Orchestrator"}),
        ({"product": "demo", "seats": {"orchestrator": "Orc-Demo"}}, {"orc", "Orc-Demo"}),
        ({"product": "demo", "orc_name": "Demo-Orc"}, {"orc", "Orchestrator"}),
        ({"product": "demo", "seats": {"orchestrator": ""}}, {"orc", "Orchestrator"}),
    ],
)
def test_manifest_roles_selects_designers_and_orders_channel_logs(config, expected_orcs):
    root = Path("team-root")
    config_with_designers = {
        **config,
        "assistants": [
            {"name": "Zeta", "role": "designer", "tier": "design"},
            {"name": "Other", "role": "reviewer", "tier": "review"},
            {"name": "Alpha", "role": "designer", "external": True, "tier": "design"},
            {"name": "Middle", "role": "designer"},
        ],
    }
    assert manifest_roles(config_with_designers, root) == (
        expected_orcs,
        {"Alpha", "Middle", "Zeta"},
        [
            Path("team-root/team/general.log"),
            Path("team-root/team/Alpha.log"),
            Path("team-root/team/Middle.log"),
            Path("team-root/design/Zeta/ledger/channel.log"),
        ],
    )
    assert manifest_roles(config, root) == (
        expected_orcs, set(), [Path("team-root/team/general.log")]
    )
