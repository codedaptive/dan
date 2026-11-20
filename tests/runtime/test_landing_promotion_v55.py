from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example", guard="Kong",
                           cmd=lambda verb: f"/fixture/v2/bin/codeteam2 {verb} /fixture/team.toml")


@pytest.fixture
def module(load_session_module):
    return load_session_module("landing_promotion_v55", SimpleNamespace(
        landing=lambda t: True, land_v55=lambda t: True, landing_branch=lambda t: "landed-x"))


def test_landing_promotion_v55_full_text(module, team):
    assert module.landing_promotion_v55(team) == (
        "`main` moves only when the landing script publishes an approved squash; a publish is the last step. "
        "`codeteam-land /fixture/team.toml validate-run` tests the tip of `main` afterwards, and a failure opens a fix work order for the "
        "zone of the squash that broke it (fix forward).\n\n"
        "`orc` is a zone like the others: your own work, the designer's and Nagatha's (docs, rulings, specs, "
        "shared build files). Its folder is the whole repository, and you are its coordinator.\n\n"
        "1. `codeteam-land /fixture/team.toml wo-cut orc <name> --paths <path> ...`, then edit and `jj commit` in that folder.\n"
        "2. `codeteam-land /fixture/team.toml join <name>`. Exit 3: rebased onto the moved zone; check again and join again. Exit 2: "
        "conflicted.\n"
        "3. `codeteam-land /fixture/team.toml zit orc`.\n"
        "4. `codeteam-land /fixture/team.toml squash orc [-m <message>]` (exit 2: conflicted), then ask Kong for approval in one message marked fresh (the loop clears his session before delivering it). The message is his whole brief; put the squash's change ID in each `<change>`: `/fixture/v2/bin/codeteam2 say /fixture/team.toml general Orc-Example --fresh REQUEST Kong \"ready for approval: <change> (zone orc). Read it: codeteam-land /fixture/team.toml show <change>. Your latest verdict and findings on it: codeteam-land /fixture/team.toml findings <change> --by Kong. Approve: codeteam-land /fixture/team.toml approve <change> <commit>.\"`\n"
        "5. Kong reviews it and approves it (`codeteam-land /fixture/team.toml approve <change> <commit>`); his findings come back to you.\n"
        "6. Nagatha lands it with the next batch: `codeteam-land /fixture/team.toml land-change` (or `--all`) lands "
        "every approved, waiting squash together, then `codeteam-land /fixture/team.toml land-verdict pass` or "
        "`codeteam-land /fixture/team.toml land-verdict fail --failure \"<file:line what>\"` gives the batch one "
        "verdict. Before landing a single squash she checks whether another is about to be approved and may wait "
        "for it. A conflict or a failure in your code comes back to you with the same change ID.\n\n"
        "The designer cuts and joins its own request folders; the orc zone's `zit`, `squash` and the message to "
        "Kong are yours. Nobody commits on `main` or `integration` directly; the guard refuses it."
    )


def test_landing_promotion_v55_step4_fresh_ask_to_kong(module, team):
    step4 = next(line for line in module.landing_promotion_v55(team).splitlines() if line.startswith("4. "))
    assert step4 == (
        "4. `codeteam-land /fixture/team.toml squash orc [-m <message>]` (exit 2: conflicted), then ask Kong for approval in one message marked fresh (the loop clears his session before delivering it). The message is his whole brief; put the squash's change ID in each `<change>`: `/fixture/v2/bin/codeteam2 say /fixture/team.toml general Orc-Example --fresh REQUEST Kong \"ready for approval: <change> (zone orc). Read it: codeteam-land /fixture/team.toml show <change>. Your latest verdict and findings on it: codeteam-land /fixture/team.toml findings <change> --by Kong. Approve: codeteam-land /fixture/team.toml approve <change> <commit>.\"`"
    )


def test_landing_promotion_v55_step4_guard_falls_back_to_orc(module, team):
    team.guard = None
    step4 = next(line for line in module.landing_promotion_v55(team).splitlines() if line.startswith("4. "))
    assert '/fixture/v2/bin/codeteam2 say /fixture/team.toml general Orc-Example --fresh REQUEST Orc-Example "' in step4
    assert 'codeteam-land /fixture/team.toml findings <change> --by Orc-Example.' in step4
