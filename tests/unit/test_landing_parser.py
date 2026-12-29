# codechi:test zut
"""The parser takes the landing commands and refuses the removed ones."""
import pytest
from dan.landing.main.cli import parser


@pytest.mark.parametrize("argv,error", [
    pytest.param(["land", "wo"], "invalid choice", id="land"),
    pytest.param(["recheck-run"], "invalid choice", id="recheck-run"),
    pytest.param(["land-one", "wo"], "invalid choice", id="land-one"),
    pytest.param(["land-next", "wo"], "invalid choice", id="land-next"),
    pytest.param(["wo-tag", "wo"], "invalid choice", id="wo-tag"),
    pytest.param(["feature-done", "feature"], "invalid choice", id="feature-done"),
    pytest.param(["backfill-wos", "--since", "2026-01-01"], "invalid choice", id="backfill-wos"),
    pytest.param(["promote", "abc"], "invalid choice", id="promote"),
    pytest.param(["migrate-v54"], "invalid choice", id="migrate-v54"),
    pytest.param(["alpha-bisect", "abc"], "invalid choice", id="alpha-bisect"),
    pytest.param(["migrate", "plan"], "invalid choice", id="migrate"),
    pytest.param(["doc-fix", "wo", "-m", "fix"], "invalid choice", id="doc-fix"),
    pytest.param(["wo-pull", "wo"], "invalid choice", id="wo-pull"),
    pytest.param(["queue", "--waiting-on", "name"], "unrecognized arguments", id="queue-waiting-on"),
    pytest.param(["wo-cut", "--attempt-of", "predecessor"], None, id="wo-cut-attempt-without-positionals"),
    pytest.param(["queue"], None, id="queue"),
    pytest.param(["validate-run"], None, id="validate-run"),
    pytest.param(["queue-run"], None, id="queue-run"),
    pytest.param(["validate-suite"], None, id="validate-suite"),
    pytest.param(["combined-tests-run"], None, id="combined-tests-run"),
    pytest.param(["combined-tests-check", "app=lib"], None, id="combined-tests-check"),
    pytest.param(["combined-tests-check"], "required", id="combined-tests-check-missing-folder"),
    pytest.param(["g7-run"], "invalid choice", id="g7-run"),
    pytest.param(["g7-check", "app=lib"], "invalid choice", id="g7-check"),
])
def test_parser_commands(argv, error, capsys):
    if error is None:
        parsed = parser().parse_args(["m.toml", *argv])
        assert parsed.cmd == argv[0]
        if argv[0] == "wo-cut":
            assert parsed.attempt_of == "predecessor"
    else:
        with pytest.raises(SystemExit) as failure:
            parser().parse_args(["m.toml", *argv])
        assert failure.value.code == 2
        assert error in capsys.readouterr().err
