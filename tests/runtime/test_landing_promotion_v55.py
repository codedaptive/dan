from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", root=Path("/fixture/team"), manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example", designers=lambda: ["Designer"],
                           m={"land": {"v55": True}})


@pytest.fixture
def module(load_session_module, runtime_codeteam, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", Path("/fixture/tools"))
    return load_session_module("landing_promotion_v55", runtime_codeteam)


@pytest.mark.parametrize("history", [pytest.param(None, id="jj"), pytest.param("ccwuji", id="ccwuji")])
def test_landing_promotion_v55_full_text(module, team, history):
    if history:
        team.m["land"]["history"] = history
    text = module.landing_promotion_v55(team)
    if history:
        assert 'ccwuji save "<sentence>"' in text
        assert "jj commit" not in text
        return
    assert text == (
        "`main` moves only when the landing script publishes an approved squash; a publish is the last step. "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml validate-run` tests the tip of `main` afterwards, and a failure opens a fix work order for the "
        "zone of the squash that broke it (fix forward).\n\n"
        "`orc` is a zone like the others: your own work, the designer's and Nagatha's (docs, rulings, specs, "
        "shared build files). Its folder is the whole repository, or the --paths you cut it with plus the files they need, and you are its coordinator. "
        "A widen adds the generated files its changed inputs give, where the manifest's `[land.generated]` table lists them and its `orchestrator_owns` does not name them; a whole-repository folder already holds them all.\n\n"
        "1. `/fixture/tools/bin/codeteam-land /fixture/team.toml wo-cut orc <name> --paths <path> ...`, then edit and `jj commit` in that folder. If you change an input of a generated file (the manifest's `[land.generated]` table), cut with no `--paths` instead; that whole-tree folder already holds every generated file, so run its generator there before you commit.\n"
        "2. `/fixture/tools/bin/codeteam-land /fixture/team.toml join <name>`. Exit 3: rebased onto the moved zone; check again and join again. Exit 2: "
        "conflicted.\n"
        "3. `/fixture/tools/bin/codeteam-land /fixture/team.toml zit orc`.\n"
        "4. `/fixture/tools/bin/codeteam-land /fixture/team.toml squash orc [-m <message>]` (exit 2: conflicted), then message Kong \"ready for approval\" with "
        "the squash's change ID.\n"
        "5. Kong reviews it and approves it (`/fixture/tools/bin/codeteam-land /fixture/team.toml approve <change> <commit>`); his findings come back to you.\n"
        "6. Nagatha lands it with the next batch: `/fixture/tools/bin/codeteam-land /fixture/team.toml land-change` (or `--all`) lands "
        "every approved, waiting squash together, then `/fixture/tools/bin/codeteam-land /fixture/team.toml land-verdict pass` or "
        "`/fixture/tools/bin/codeteam-land /fixture/team.toml land-verdict fail --failure \"<file:line what>\"` gives the batch one "
        "verdict. Before landing a single squash she checks whether another is about to be approved and may wait "
        "for it. A conflict or a failure in your code comes back to you with the same change ID.\n\n"
        "The designer cuts and joins its own request folders; the orc zone's `zit`, `squash` and the message to "
        "Kong are yours. Nobody commits on `main` or `integration` directly; the guard refuses it."
    )
