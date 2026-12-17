# codechi:test zut
"""Dan indexes the folders it makes in Ting and drops the index of those it removes."""
import pytest

from dan.landing.folders import ting_index
from dan.testing.landing_folders import folder_case
from dan.model.process import Result


@pytest.mark.parametrize("call,args", [(ting_index.index_folder, ["init", "-y"]),
                                       (ting_index.forget_folder, ["uninit", "--force"])])
def test_ting_is_told(tmp_path, call, args):
    ports = folder_case()
    ports.files.ensure_folder(tmp_path)
    ports.find_tool = lambda name: (name, [])
    seen = []
    ports.proc.programs["ccting"] = lambda c: (seen.append(c.argv) or 0, Result(0, b""))
    call(ports, tmp_path)
    assert seen == [("ccting", *args, str(tmp_path))]


def test_no_ting_does_nothing(tmp_path):
    ports = folder_case()
    ports.find_tool = lambda name: (None, [])
    ting_index.index_folder(ports, tmp_path)


def test_index_later_does_not_wait(tmp_path):
    ports = folder_case()
    ports.find_tool = lambda name: (name, [])
    started = []
    ports.proc.spawn_detached = lambda argv, **kw: started.append(list(argv)) or 1
    ting_index.index_folder_later(ports, tmp_path)
    assert started == [["ccting", "init", "-y", str(tmp_path)]]
