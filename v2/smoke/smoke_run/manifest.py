"""manifest: the smoke team's manifest text (lab mode, or the factory flow with the reviewer and lander seats)."""
import textwrap

from .constants import LANDER, REVIEWER, V2

FACTORY_TOP = f'builder = "{LANDER}"\nguard = "{REVIEWER}"\nguard_per = "feature"\n'
FACTORY = textwrap.dedent(f"""\

    [[assistants]]
    name = "{REVIEWER}"
    agent = "kong-opus-5-5-medium"
    job = "Guard and auditor: reviews each feature pushed to exchange against the specs"
    tier = "exchange"
    permission_mode = "bypassPermissions"

    [[assistants]]
    name = "{LANDER}"
    agent = "nagatha-opus-5-5-medium"
    job = "Builder: puts integration in order, runs the whole suite, promotes to main"
    tier = "integration"
    permission_mode = "bypassPermissions"
    """)


def manifest(name, project, root, factory=False, session="codeteam"):
    head = textwrap.dedent(f"""\
        # codeteam v2 smoke run (written by v2/smoke/run.py): sandbox only.
        product = "{name}"
        mode = "{'factory' if factory else 'lab'}"
        repo = "{project}"
        base = "main"
        lane_branch_prefix = "lane/"
        worktree_root = "{root}"
        claude_source = "{V2 / 'smoke' / ('claude-fab' if factory else 'claude')}"
        """)
    return head + (FACTORY_TOP if factory else "") + _rest(name, session) + (FACTORY if factory else "")


def _rest(name, session="codeteam"):
    return textwrap.dedent(f"""\
        orc_agent = ""
        lane_agent = ""
        lane_coder = ""
        model = "claude-sonnet-5-5"
        lane_model = "claude-haiku-5-5"
        effort = "medium"
        lane_effort = "low"
        lane_permission_mode = "bypassPermissions"
        orc_permission_mode = "bypassPermissions"
        compact_window = 200000
        orc_compact_window = 200000

        [seats]
        orchestrator = "Orc-{name.capitalize()}"

        [env]
        ZONE_TEST = "make --no-print-directory test-one DIR=$(ZONE)"
        ZONE_TEST_FLAGS = "--single --timeout 600"

        [v2]
        herdr_session = "{session}"
        cap = 1
        swap_idle_min = 1
        blocked_alert_min = 1
        agent = ""
        mcp = false

        [[lanes]]
        name = "alpha"
        path = "zones/alpha"
        role = "zone"

        [[lanes]]
        name = "beta"
        path = "zones/beta"
        role = "zone"
        """)
