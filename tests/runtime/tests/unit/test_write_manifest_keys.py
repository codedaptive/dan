# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.init.write_manifest_keys import write_manifest_keys


@pytest.mark.parametrize("text, top, branches, expected", [
    ('name = "team"\n[branches]\nbase = "main"\n[other]\nx = 1\n',
     {"owner": "alice"}, {"work": "develop"},
     'name = "team"\nowner = "alice"\n[branches]\nwork = "develop"\nbase = "main"\n[other]\nx = 1\n'),
    ('name = "team"\n[branches]\nbase = "main"\nwork = ""\n[other]\nx = 1\n',
     {}, {"work": "develop"},
     'name = "team"\n[branches]\nbase = "main"\nwork = "develop"\n[other]\nx = 1\n'),
    ('name = [\n', {"owner": "alice"}, {"work": "develop"}, None),
    ('owner = "old"\n[branches]\nbase = "main"\n', {"owner": "alice"}, {}, None),
], ids=["written", "blank-answer-in-place", "invalid-toml", "existing-top-key"])
def test_write_manifest_keys(text, top, branches, expected):
    files = FakeFiles(Path("/memory"), clock=FakeClock())
    manifest = Path("/memory/team.toml")
    files.write_text(manifest, text)
    if expected is None:
        with pytest.raises(SystemExit) as exc:
            write_manifest_keys(files, manifest, top, branches)
        assert str(exc.value).startswith(f"{manifest}: ")
        assert files.read_text(manifest) == text
    else:
        write_manifest_keys(files, manifest, top, branches)
        assert files.read_text(manifest) == expected
