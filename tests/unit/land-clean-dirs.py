"""Cleanup directories come from the current zone makefile."""
import importlib

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_clean_dirs")


def test_clean_dirs_reads_zone_makefile(tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "HERE", tmp_path / "bin")
    (tmp_path / "zone").mkdir()
    (tmp_path / "zone" / "zone.mk").write_text(
        "OTHER = ignored\nCLEAN_DIRS ?= dist cargo-target\nMORE = ignored\n"
    )
    assert cl.clean_dirs() == ("dist", "cargo-target")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
