from pathlib import Path

import pytest
from dan.paths.env_name import env_name


@pytest.fixture
def cargo(ports, tmp_path):
    tool = tmp_path / "tools/cargo"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_atomic(tool, "cargo", mode=0o700)
    ports.env.update({"PATH": str(tool.parent), env_name("CODETEAM_BUILDQ_TICK"): "0.1"})
    ports.cwd = Path("/work/team-x/proj")
    ports.git.init(str(ports.cwd))
    return str(tool)


@pytest.fixture
def fail_job_reads(ports, monkeypatch):
    def install(count, target, *, skip=0):
        read_text = ports.files.read_text
        failed = []
        seen = 0

        def read(path, **kwargs):
            nonlocal seen
            path = Path(path)
            if path == target or (path.parent == target and path.suffix == ".json"):
                seen += 1
                if skip < seen <= skip + count:
                    failed.append(path)
                    raise OSError("job read failed")
            return read_text(path, **kwargs)

        monkeypatch.setattr(ports.files, "read_text", read)
        return failed

    return install
