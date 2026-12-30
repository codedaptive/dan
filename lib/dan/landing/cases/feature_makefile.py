import sys
from pathlib import Path


def feature_makefile(tmp_path: Path, native_receipts: bool) -> str:
    record = f'\t@echo "$(DIR)" >> "{tmp_path / "make-runs"}"\n'
    clean = f'clean:\n\t@test ! -e "{tmp_path / "fail-clean"}"\n'
    if native_receipts:
        source = Path(__file__).resolve().parents[4]
        return (f"ZONE_TOOL := {source / 'bin/zone-tool'}\nZONE_JOB_WAIT := 0\nCLASS := full\n"
                f"include {source / 'zone/zone.mk'}\n"
                f".PHONY: record-run test-one clean\nzone-test-one: record-run\nrecord-run:\n{record}"
                f'test-one:\n\t@"$(ZONE_TOOL)" test-one "$(DIR)"\n{clean}')
    return f'zone-test-one:\n{record}\t@"{sys.executable}" -m pytest -q -p no:cacheprovider "$(DIR)"\n{clean}'
