"""A team on codeteam v2: the manifest, the sessions, their role files and launch scripts.

v2 replaces codeteam's runtime (windows, launching, delivering messages, knowing who is
working or stuck) and keeps its process: the manifest format, the worktrees, the roles, the
zone guard and the git flow. So it loads codeteam v1 as a library for everything that is not
runtime, and points the runtime commands in every role file at codeteam2.
"""
# Tests reach uuid through the package (team_module.uuid in integration/test_switch_on.py and
# integration/test_launch_task_list.py): it is the shared module, so a patch of uuid.uuid4 reaches team_write_launch_script.
import uuid  # noqa: F401

from .agent_name import agent_name  # noqa: F401
from .constants import CODETEAM2, CT_HOME, V2_DIR  # noqa: F401
from .default_warm_s import default_warm_s  # noqa: F401
from .load_v1 import load_v1, v1  # noqa: F401
from .merge_starts import START_FIELDS, merge_starts  # noqa: F401
from .session import Session  # noqa: F401
from .team import Team  # noqa: F401
from .team_init import RUNTIME_VERBS  # noqa: F401
