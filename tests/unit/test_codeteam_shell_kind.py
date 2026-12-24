# codechi:test zut
import pytest

import dan.zone.selection as module


@pytest.mark.parametrize("text, expected", [
    ('if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then\nfi\n', None),
    ('VAL=; [ "$CODETEAM_TEST_GROUP" = validation ] && VAL=1\n', None),
    ('test_group="${CODETEAM_TEST_GROUP:-${GROUP:-unit}}"\n', None),
    ('echo "${CODETEAM_TEST_GROUP-unset}"\n', None),
    ('echo "$GROUP"\n', None),
    ('echo "${GROUP-unset}"\n', None),
    ('echo "$GROUPS"\n', "unit"),
    ('echo "$GROUP_ID"\n', "unit"),
    ('echo "$CODETEAM_TEST_GROUPS"\n', "unit"),
    ('echo "$CODETEAM_TEST_GROUP_ID"\n', "unit"),
    ('echo "$CCDAN_TEST_GROUP"\n', "unit"),
    ('export -n GROUP CODETEAM_TEST_GROUP\n', "unit"),
    ('env CODETEAM_TEST_GROUP=integration cmd\n', "unit"),
    ('unset CODETEAM_TEST_GROUP\n', "unit"),
    ('echo ok\n', "unit"),
])
def test_shell_variable_expansion_classifies_unnamed_file(tmp_path, text, expected, shared_files):
    path = tmp_path / "test_case.sh"
    shared_files.write(path, text)
    assert module.shell_test_kind(path, "tests/test_case.sh", files=shared_files) == expected


def test_folder_kind_overrides_group_read(tmp_path, shared_files):
    path = tmp_path / "test_case.sh"
    shared_files.write(path, 'echo "$CODETEAM_TEST_GROUP"\n')
    assert module.shell_test_kind(path, "zone/tests/integration/test_case.sh", files=shared_files) == "integration"


def test_unreadable_unnamed_file_defaults_to_unit(tmp_path, shared_files):
    path = tmp_path / "test_case.sh"
    shared_files.ensure_folder(path)
    assert module.shell_test_kind(path, "tests/test_case.sh", files=shared_files) == "unit"
