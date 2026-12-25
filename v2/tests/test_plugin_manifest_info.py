# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.plugin.manifest_info import manifest_info


@pytest.mark.parametrize(("product_line", "expected"), [
    pytest.param('product = "alpha"\n', ("alpha", "codeteam"), id="set"),
    pytest.param("", ("acme", "codeteam"), id="missing"),
    pytest.param('product = ""\n', ("acme", "codeteam"), id="blank"),
])
def test_manifest_info(product_line, expected):
    files = FakeFiles("/home/user", clock=FakeClock())
    files.write_text("/home/user/acme.toml", product_line + '[v2]\nherdr_session = "codeteam"\n')

    assert manifest_info(SimpleNamespace(files=files), "/home/user/acme.toml") == expected
