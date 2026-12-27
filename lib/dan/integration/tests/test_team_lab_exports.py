# codechi:test zit
def test_lab_lane_exports_no_exchange(sessions):
    ports, _, _ = sessions(lab=True)
    seats = ports.seats
    team = seats.team_json()
    paths = seats.lane_paths("alpha", team["lanes"]["alpha"])
    assert paths.exchange is None
    rows = seats.launch_config("alpha", seats.launch_target(team, "alpha")).exports
    assert [value for key, value in rows if key == "CODETEAM_EXCHANGE"] == []
    assert [key for key, _ in rows if key in ("CODETEAM_SWT", "MAKEFILES")] == ["CODETEAM_SWT", "MAKEFILES"]
