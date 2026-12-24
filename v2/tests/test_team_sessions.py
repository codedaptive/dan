# codechi:test zut


def test_sessions(external_seat_team):
    assert [seat.key for seat in external_seat_team.sessions()] == ["orc", "Helper", "alpha"]
