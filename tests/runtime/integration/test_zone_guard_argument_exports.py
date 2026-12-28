# codechi:test zit
import pytest

from zone_guard_config_seats import check_config_write, config_seat

_PAIRS = "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=x"


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param(seat, command,
                 "so the guard cannot tell which variable it sets"
                 if seat == "zoned" and ("parameter-name" in name or name.startswith("declare-brace")) else refused,
                 id=f"{seat}-{name}")
    for seat in ("kong", "zoned")
    for name, command, refused in (
        ("eval-export", f"frob \"eval 'export {_PAIRS}'; make build\"", "`make`"),
        ("declare-brace-export", f"frob 'declare {{-x,}} {_PAIRS}; make build'", "`make`"),
        ("declare-brace-dynamic-name", "frob 'declare {-x,} $X; make build'", ("`make`", "export name")),
        ("set-brace-allexport", f"frob 'set {{-a,}}; {_PAIRS}; make build'", "`make`"),
        ("then-set-a", f"frob 'if true; then set -a; fi; {_PAIRS}; make build'", "`make`"),
        ("eval-export-ordinary-control", "frob \"eval 'export X=1'; make build\"", False),
        ("then-no-set-control", f"frob 'if true; then echo hi; fi; {_PAIRS}; make build'", False),
        ("eval-dynamic-export", 'frob "X=1; eval \\"export Y=\\$X\\"; make build"', ("`make`", "export name")),
        ("export-parameter-name", "frob 'export $X; make build'", ("`make`", "export name")),
        ("export-quoted-parameter-name", 'frob \'export "$N"=v; make build\'', ("`make`", "export name")),
        ("export-dynamic-value-control", 'frob \'export X="$Y"; make build\'', False),
        ("export-parameter-name-env-c", "frob 'export $X; env -C . make build'", ("`make`", "export name")),
        ("top-eval-dynamic-export", 'X=1; eval "export Y=$X"; make build', ("`make`", "export name")),
        ("top-eval-dynamic-export-env-c", 'X=1; eval "export Y=$X"; env -C . make build', ("`make`", "export name")),
        ("git-after-export-parameter-name", "frob 'export $X; git status'", "GIT_CONFIG_GLOBAL"),
        ("top-git-after-export-parameter-name", 'export "$N"=v; git status', "GIT_CONFIG_GLOBAL"),
        ("top-plain-export-control", "export X=1; make build", False),
    )
] + [
    pytest.param("zoned", 'export "$N"=v; make build', "so the guard cannot tell which variable it sets",
                 id="zoned-top-export-parameter-name"),
    pytest.param("zoned", 'export "$N"=v; env -C . make build', "so the guard cannot tell which variable it sets",
                 id="zoned-top-export-parameter-name-env-c"),
    pytest.param("zoned", 'export "$N"=v; sudo -D . make build', "so the guard cannot tell which variable it sets",
                 id="zoned-top-export-parameter-name-sudo-d"),
    pytest.param("kong", "frob 'export $X; sudo -D . make build'", ("`make`", "export name"),
                 id="kong-export-parameter-name-sudo-d"),
    pytest.param("kong", 'export "$N"=v; make build', ("`make`", "export name"),
                 id="kong-top-export-parameter-name"),
    pytest.param("kong", "declare {-x,} $X; make build", ("export name",),
                 id="kong-top-declare-brace-dynamic-name"),
    pytest.param("kong", f"set {{-a,}}; {_PAIRS}; make build", "`GIT_CONFIG_KEY_0=core.fsmonitor`",
                 id="kong-top-set-brace-allexport"),
    pytest.param("kong", 'frob "X=\'export PAIRS\'; eval \\"$X\\"; make build"',
                 ("`make`", "export name"), id="kong-eval-dynamic-text-export"),
    pytest.param("kong", 'eval \'echo "$HOME"\'; make build', False,
                 id="kong-top-eval-single-quoted-dollar-control"),
    pytest.param("kong", "eval 'export $N=1'; make build", ("export name",),
                 id="kong-top-eval-single-quoted-export-parameter-name"),
    pytest.param("kong", 'eval "export Y=$X"; make build', ("`make`", "export name"),
                 id="kong-top-eval-double-quoted-dynamic-export"),
    pytest.param("kong", 'eval "$X"; make build', ("export name",),
                 id="kong-top-eval-double-quoted-dynamic-text"),
    pytest.param("kong", 'eval "echo $HOME"; make build', ("export name",),
                 id="kong-top-eval-double-quoted-dollar-text"),
    pytest.param("kong", 'env -S \'eval echo\' "$X"; make build', ("export name",),
                 id="kong-env-split-eval-double-quoted-dollar"),
    pytest.param("kong", "env -S 'eval echo' $X; make build", ("export name",),
                 id="kong-env-split-eval-unquoted-dollar"),
    pytest.param("orc", 'frob "X=1; eval \\"export Y=\\$X\\"; make build"', False,
                 id="orc-eval-dynamic-export"),
    pytest.param("orc", "frob 'export $X; make build'", False, id="orc-export-parameter-name"),
    pytest.param("orc", "frob 'export $X; env -C . make build'", False,
                 id="orc-export-parameter-name-env-c"),
    pytest.param("orc", 'X=1; eval "export Y=$X"; make build', False,
                 id="orc-top-eval-dynamic-export"),
    pytest.param("orc", 'X=1; eval "export Y=$X"; env -C . make build', False,
                 id="orc-top-eval-dynamic-export-env-c"),
    pytest.param("orc", 'frob "X=\'export PAIRS\'; eval \\"$X\\"; make build"', False,
                 id="orc-eval-dynamic-text-export"),
    pytest.param("orc", 'export "$N"=v; make build', False, id="orc-top-export-parameter-name"),
    pytest.param("orc", 'export "$N"=v', False, id="orc-top-export-parameter-name-alone"),
    pytest.param("orc", 'export "$N"=v; git status', "GIT_CONFIG_GLOBAL",
                 id="orc-top-git-after-export-parameter-name"),
    *(pytest.param(seat, 'export X="$(git -c include.path=f status)"', "include.path",
                   id=f"{seat}-export-value-substitution-include") for seat in ("orc", "kong")),
    *(pytest.param(seat, f"export PARALLEL=; echo {'{x,y}' * 9}; parallel echo ::: a",
                   ("`parallel` with `PARALLEL` set",), id=f"{seat}-brace-over-limit-unknown-exports")
      for seat in ("kong", "zoned")),
    *(pytest.param(seat, "export PARALLEL=; echo a; parallel echo ::: a", False,
                   id=f"{seat}-brace-over-limit-control") for seat in ("kong", "zoned")),
])
def test_config_write_argument_exports(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)


@pytest.mark.parametrize("seat,session,command,refused", [
    pytest.param("kong", {"GIT_DIR": ""}, "frob 'read GIT_DIR; git frob'", ("`GIT_DIR`",),
                 id="kong-session-git-dir-argument-read"),
    pytest.param("kong", {}, "frob 'read GIT_DIR; git frob'", False,
                 id="kong-no-session-git-dir-argument-read-control"),
])
def test_config_write_argument_exports_session(tmp_path, seat, session, command, refused):
    setup = config_seat(tmp_path, seat)
    setup[0].env.update(session)
    check_config_write(setup, command, refused)
