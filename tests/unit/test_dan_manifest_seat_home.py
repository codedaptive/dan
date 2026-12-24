# codechi:test zut
from pathlib import Path

import pytest

from dan.manifest.seat_home import seat_home


@pytest.mark.parametrize(
    ("manifest", "key", "external", "expected"),
    [
        pytest.param(
            {"seats": {"orchestrator": "Orc-Dan2x"}},
            "orc", False, Path("/t/design/Orc-Dan2x"), id="orc-display",
        ),
        pytest.param(
            {"assistants": [{"name": "kong", "tier": "exchange"}]},
            "kong", False, Path("/t/exchange/kong"), id="managed-tier",
        ),
        pytest.param(
            {"assistants": [{"name": "skippy", "home": "~/x"}]},
            "skippy", False, Path("/t/design/skippy"), id="managed-home-ignored",
        ),
        pytest.param(
            {"assistants": [{"name": "expert", "external": True, "home": "~/elsewhere"}]},
            "expert", True, Path("/h/elsewhere"), id="external-home",
        ),
        pytest.param(
            {"assistants": [{"name": "expert", "external": True, "tier": "exchange", "home": "~/elsewhere"}]},
            "expert", True, Path("/h/elsewhere"), id="external-tier-ignored",
        ),
        pytest.param(
            {"assistants": [{"name": "expert", "external": True, "home": "", "worktree": "~/wt"}]},
            "expert", True, Path("/h/wt"), id="external-empty-home",
        ),
        pytest.param({}, "shared", False, Path("/t/workcrews/shared"), id="lane"),
        pytest.param({}, "nobody", False, Path("/t/workcrews/nobody"), id="unknown"),
        pytest.param(
            {"assistants": [{"name": "kong", "tier": "design"}, {"name": "kong", "tier": "exchange"}]},
            "kong", False, Path("/t/exchange/kong"), id="repeated-name-last-tier",
        ),
    ],
)
def test_seat_home(manifest, key, external, expected):
    def unexpected_expand(value):
        raise AssertionError(f"unexpected expansion: {value}")

    expand = (lambda value: value.replace("~", "/h")) if external else unexpected_expand
    assert seat_home(manifest, Path("/t"), key, expand) == expected


@pytest.mark.parametrize(
    "assistant",
    [
        pytest.param({"name": "expert", "external": True}, id="missing-folders"),
        pytest.param({"name": "expert", "external": True, "home": "", "worktree": ""}, id="empty-folders"),
    ],
)
def test_seat_home_refuses_external_without_folder(assistant):
    def unexpected_expand(value):
        raise AssertionError(f"unexpected expansion: {value}")

    with pytest.raises(ValueError, match="expert"):
        seat_home({"assistants": [assistant]}, Path("/t"), "expert", unexpected_expand)
