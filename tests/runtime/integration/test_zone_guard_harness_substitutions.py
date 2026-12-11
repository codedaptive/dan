from functools import reduce
from pathlib import Path

import pytest

from test_zone_guard_harness_words import built, guard_decision, harness  # noqa: F401 (built: harness's fixture)


@pytest.mark.parametrize("command,expected", [
    pytest.param('echo "$(rm {R}/f)"', "deny", id="dollar-double-quoted-rm-harness"),
    pytest.param('echo "`touch {R}/x`"', "deny", id="backtick-double-quoted-touch-harness"),
    pytest.param("x=$(cp /tmp/a {R}/f)", "deny", id="dollar-assignment-cp-harness"),
    pytest.param('echo "$(date)"', "allow", id="dollar-date-allowed"),
    pytest.param('echo "$(touch {T}/x)"', "allow", id="dollar-touch-outside-allowed"),
    pytest.param('echo "$(rm {R}/f"', "deny", id="dollar-unclosed-refused"),
    pytest.param(reduce(lambda inner, _: f'cd {{S}}; cd {{W}}; cd {{O}}; echo "$({inner})"', range(10), "date"), "deny",
                 id="nested-substitutions-past-budget-refused"),
    pytest.param("bash -c 'echo $(cd {R} && rm f)'", "deny", id="shell-line-cd-harness-rm"),
    pytest.param("xargs sh -c 'echo $(cd {R} && rm f)'", "deny", id="runner-line-cd-harness-rm"),
    pytest.param("""bash -c 'echo "$(date)"'""", "allow", id="shell-line-date-allowed"),
])
def test_harness_command_substitutions(harness, tmp_path, command, expected):
    paths, _ = harness
    paths["T"] = Path("/private/tmp") / tmp_path.name
    assert guard_decision(harness, command) == expected
