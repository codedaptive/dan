# codechi:test zut
import json
import plistlib

import pytest


from codeteam2.helpers.seat_of_sid import seat_of_sid




@pytest.mark.parametrize(
    "sid, broken, expected_team, expected_seat",
    [
        ("alpha-current", None, "alpha", "lane/alpha"),
        ("beta-current", None, "beta", "staff/beta"),
        ("beta-earlier", None, "beta", "staff/beta"),
        ("unknown", None, None, None),
        ("beta-current", "manifest", "beta", "staff/beta"),
        ("beta-current", "state", "beta", "staff/beta"),
        ("beta-current", "plist", "beta", "staff/beta"),
        ("beta-current", "elsewhere", "beta", "staff/beta"),
        ("gamma-current", None, "gamma-stem", "lane/gamma"),
    ],
    ids=["current-first-team", "current-second-team", "earlier-sid", "unknown-sid",
         "bad-manifest", "bad-state", "bad-plist", "manifest-elsewhere", "landing-root-default"],
)
def test_seat_of_sid(tmp_path, monkeypatch, sid, broken, expected_team, expected_seat):
    monkeypatch.setenv("HOME", str(tmp_path))
    agents = tmp_path / "LaunchAgents"
    agents.mkdir()
    for team, label, seat, current, earlier in (
        ("alpha", "com.bob.codeteam-recheck", "lane/alpha", "alpha-current", []),
        ("beta", "com.codeteam.codeteam-land", "staff/beta", "beta-current",
         [{"sid": "beta-earlier", "ended_at": 123.0}]),
        ("gamma-stem", "com.codeteam.codeteam-land", "lane/gamma", "gamma-current", []),
    ):
        manifest = tmp_path / f"{team}.toml"
        if team == "beta" and broken == "elsewhere":
            manifest = tmp_path / "other-checkout" / "elsewhere" / "beta.toml"
            manifest.parent.mkdir(parents=True)
        root = tmp_path / "devlop" / "team-gamma-stem" if team == "gamma-stem" else tmp_path / team
        state = root / "team" / "v2" / "state.json"
        state.parent.mkdir(parents=True)
        manifest.write_text('product = "gamma"\n' if team == "gamma-stem" else
                            f'product = "{team}"\nworktree_root = {json.dumps(str(root))}\n')
        state.write_text(json.dumps({seat: {"sid": current, "earlier_sids": earlier}}))
        plist = agents / f"{label}.{team}.plist"
        plist.write_bytes(plistlib.dumps({"ProgramArguments": [
            "/usr/bin/python3", f"/another-checkout/{team}", str(manifest), "run",
        ]}))
        if team == "alpha":
            if broken == "manifest":
                manifest.write_text("[invalid toml")
            elif broken == "state":
                state.write_text("{invalid json")
            elif broken == "plist":
                plist.write_bytes(b"invalid plist")

    expected = None if expected_team is None else (
        (tmp_path / "devlop" / "team-gamma-stem" if expected_team == "gamma-stem" else tmp_path / expected_team)
        / "team" / "v2" / "state.json", expected_seat,
        (tmp_path / "other-checkout" / "elsewhere" / "beta.toml" if broken == "elsewhere"
         else tmp_path / f"{expected_team}.toml"),
    )
    assert seat_of_sid(sid, agents) == expected
