import pytest

import codeteam_shell_kind as module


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
    ('export -n GROUP CODETEAM_TEST_GROUP\n', "unit"),
    ('env CODETEAM_TEST_GROUP=integration cmd\n', "unit"),
    ('unset CODETEAM_TEST_GROUP\n', "unit"),
    ('echo ok\n', "unit"),
])
def test_shell_variable_expansion_classifies_unnamed_file(tmp_path, text, expected):
    path = tmp_path / "test_case.sh"
    path.write_text(text)
    assert module.shell_test_kind(path, "tests/test_case.sh") == expected


def test_folder_kind_overrides_group_read(tmp_path):
    path = tmp_path / "test_case.sh"
    path.write_text('echo "$CODETEAM_TEST_GROUP"\n')
    assert module.shell_test_kind(path, "zone/tests/integration/test_case.sh") == "integration"


def test_unreadable_unnamed_file_defaults_to_unit(tmp_path):
    path = tmp_path / "test_case.sh"
    path.write_text('echo "$GROUP"\n')
    path.chmod(0)
    try:
        assert module.shell_test_kind(path, "tests/test_case.sh") == "unit"
    finally:
        path.chmod(0o600)
