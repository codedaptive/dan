# codechi:test zut
from dan.model.jobs import PREFIX, herdr_label


def test_server_labels():
    assert herdr_label("a_b/é") == f"{PREFIX}.codeteam2.herdr.a_5fb_2f_c3_a9"
    assert herdr_label("a/b") != herdr_label("a_2fb")
