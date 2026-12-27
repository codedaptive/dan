import pytest

from zone_guard_scratch_fixtures import guard, scratch


@pytest.mark.parametrize("command,refused,token", [
    pytest.param("export PARALLEL=; eval 'read PARALLEL <<< x'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-read"),
    pytest.param("export PARALLEL=; eval 'printf -v PARALLEL %s x'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-printf"),
    pytest.param("export PARALLEL=; eval 'mapfile PARALLEL <<< x'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-mapfile"),
    pytest.param("export PARALLEL=; eval 'read PARALLEL' <<< x; eval 'parallel echo ::: a'", True, "with `PARALLEL` set", id="eval_setters-eval-read-eval-parallel"),
    pytest.param("export PARALLEL=; for PARALLEL in x; do :; done; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-for"),
    pytest.param("export PARALLEL=; select PARALLEL in x; do break; done; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-select"),
    pytest.param("export PARALLEL=; (( PARALLEL = 5 )); parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-arithmetic-assign"),
    pytest.param("export PARALLEL=; (( PARALLEL++ )); parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-arithmetic-increment"),
    pytest.param("export PARALLEL=; : $(( PARALLEL = 5 )); parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-arithmetic-expansion"),
    pytest.param("export PARALLEL=; : ${PARALLEL:=--profile=x}; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-parameter-colon-assign"),
    pytest.param("export PARALLEL=; : ${PARALLEL=--profile=x}; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-parameter-assign"),
    pytest.param("export PARALLEL=; eval 'for PARALLEL in x; do :; done'; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-eval-for"),
    pytest.param("PARALLEL_SHELL=/tmp/x parallel echo ::: a", True, "with `PARALLEL_SHELL` set", id="eval_setters-shell-inline"),
    pytest.param("export PARALLEL_SHELL=/tmp/x; parallel echo ::: a", True, "with `PARALLEL_SHELL` set", id="eval_setters-shell-export"),
    pytest.param("PARALLEL_SHELL= parallel echo ::: a", False, None, id="eval_setters-shell-empty"),
    pytest.param("for PARALLEL in x; do :; done; parallel echo ::: a", False, None, id="eval_setters-for-unexported"),
    pytest.param(": ${PARALLEL:=x}; parallel echo ::: a", False, None, id="eval_setters-parameter-unexported"),
    pytest.param("export PARALLEL=; wait -p PARALLEL; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-wait"),
    pytest.param("export PARALLEL=; read -a PARALLEL <<< x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-read-array"),
    pytest.param("export PARALLEL=; readonly PARALLEL=x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-readonly"),
    pytest.param("export PARALLEL=; local PARALLEL=x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-local"),
    pytest.param("set -a; PARALLEL=x; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-set-a"),
    pytest.param("set -o allexport; read PARALLEL; parallel echo ::: a", True, "with `PARALLEL` set", id="eval_setters-proof-allexport-read"),
])
def test_parallel_setters(guard, command, refused, token):
    guard(command, refused, token)


@pytest.mark.parametrize("command,token", [
    pytest.param("export PARALLEL=; eval 'read PARALLEL <<< x'; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-eval-read"),
    pytest.param("export PARALLEL=; eval 'printf -v PARALLEL %s x'; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-eval-printf"),
    pytest.param("export PARALLEL=; eval 'mapfile PARALLEL <<< x'; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-eval-mapfile"),
    pytest.param("export PARALLEL=; : ${PARALLEL:=--profile=x}; parallel echo ::: a", "with `PARALLEL` set", id="eval_setters-packages-parameter-colon-assign"),
    pytest.param("PARALLEL_SHELL=/tmp/x parallel echo ::: a", "with `PARALLEL_SHELL` set", id="eval_setters-packages-shell-inline"),
    pytest.param("export PARALLEL_SHELL=/tmp/x; parallel echo ::: a", "with `PARALLEL_SHELL` set", id="eval_setters-packages-shell-export"),
])
def test_parallel_setters_packages_only(guard, command, token):
    guard(command, True, token, packages_only=True)
