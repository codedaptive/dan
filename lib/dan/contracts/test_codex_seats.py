# codechi:test zit
import pytest

from dan.model.codex_launch_refused import CodexLaunchRefused


def test_codex_bin(codex_seats):
    build, _, _, _ = codex_seats
    assert build().codex_bin == "/opt/tools/codex"


@pytest.mark.parametrize("seat", ["orc", "alpha"])
def test_snapshot(codex_seats, seat):
    build, home, _, digest = codex_seats
    assert build().snapshot(seat) == str(home / "profiles" / f"dan-toy-{seat}-{digest}.toml")


def test_team_config(codex_seats):
    build, home, _, _ = codex_seats
    assert build().team_config == str(home / "config.toml")


def test_policy(codex_seats):
    build, _, policy, _ = codex_seats
    assert build().policy == str(policy)


@pytest.mark.parametrize("case,reason", [
    ("accepted", None),
    ("policy-mismatch", "config-provider"),
    ("exports-only", "policy-env-unset"),
    ("missing-trust", "codex-trust-stale"),
    ("wrong-trust", "codex-trust-stale"),
    ("missing-profile", None),
    ("missing-config", None),
])
def test_check_codex_launch(codex_seats, monkeypatch, case, reason):
    build, home, policy, digest = codex_seats
    trust = {"missing-trust": None, "wrong-trust": "0" * 64}.get(
        case, "0cbcae5314557c56e57b28e180f747b18ed858897d7489bcfc7e7ab3c58c6ac6")
    seats = build(trust)
    snapshot = home / "profiles" / f"dan-toy-orc-{digest}.toml"
    config = home / "config.toml"
    if case == "policy-mismatch":
        policy.write_text(policy.read_text().replace("http://proxy.invalid/v1", "http://other.invalid/v1"))
    if case == "exports-only":
        monkeypatch.delenv("PROXY_KEY")
    if case == "missing-profile":
        snapshot.unlink()
    if case == "missing-config":
        config.unlink()
    argv = ["/opt/tools/codex", "-p", str(snapshot), "-m", "gpt-test"]
    kwargs = dict(snapshot=str(snapshot), policy=str(policy), team_config=str(config), seat="orc", effort="high")
    if case == "accepted":
        assert seats.check_codex_launch("Orc-Toy", argv, {}, **kwargs) is None
    else:
        with pytest.raises(CodexLaunchRefused) as caught:
            seats.check_codex_launch("Orc-Toy", argv, {"PROXY_KEY": "export-value"}, **kwargs)
        assert caught.value.seat == "orc"
        if reason is not None:
            assert caught.value.reason == reason
