# codechi:test zut
import pytest

from dan.landing.shared.land_subject import land_subject


@pytest.mark.parametrize("subject,expected", [
    pytest.param("land xqvkpmxwsxstuswtkumvnlyulvqtukup (land)",
                 ("xqvkpmxwsxstuswtkumvnlyulvqtukup", "land", None), id="zone"),
    pytest.param("land slpuxpvztmpoxzoqzqruytxvmmlxmnzs (orc/rwt-docs-follow-151-doc)",
                 ("slpuxpvztmpoxzoqzqruytxvmmlxmnzs", "orc", "docs-follow-151-doc"), id="request"),
    pytest.param("land xqvkpmxwsxstuswtkumvnlyulvqtukup (zone/land)", None, id="dropped-zone-form"),
    pytest.param("Merge branch 'zone/land'", None, id="non-landing"),
    pytest.param("land xqvkpmxwsxstuswtkumvnlyulvqtukup (runtime)",
                 ("xqvkpmxwsxstuswtkumvnlyulvqtukup", "runtime", None), id="other-zone"),
])
def test_land_subject(subject, expected):
    assert land_subject(subject) == expected
