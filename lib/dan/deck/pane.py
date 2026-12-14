"""Create or reuse the one deck pane in the codeteam workspace."""
from dan.model.errors import HerdrError, ProcessError
from dan.team.constants import CODETEAM2, CT_HOME

DECK = "deck"


def pane(herdr, out, teams, no_motion=False):
    """Reuse or create the `deck` workspace and its `deck` pane, then run the deck in it. Nothing else."""
    try:
        workspace = next((w for w in herdr.workspaces()
                          if w.get("label") == DECK), None)
        if workspace is None:
            wid = herdr.workspace_create(str(CT_HOME), DECK)["workspace"]["workspace_id"]
        else:
            wid = workspace["workspace_id"]
        panes = herdr.panes(wid)
        running = next((p for p in panes if p.get("label") == DECK), None)
        if running:
            out(f"deck already running in pane {running['pane_id']}")
            return 0
        if not panes:
            out(f"herdr: workspace {wid} has no pane to run the deck in")
            return 1
        herdr.pane_rename(panes[0]["pane_id"], DECK)
        herdr.pane_run(panes[0]["pane_id"], " ".join([str(CODETEAM2), "deck", *teams,
                                                    *(["--no-motion"] if no_motion else [])]))
    except (HerdrError, ProcessError, TimeoutError, OSError) as e:
        out(f"herdr: {e}")
        return 1
    return 0
