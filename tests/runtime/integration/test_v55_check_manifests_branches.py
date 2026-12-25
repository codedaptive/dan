# codechi:test zit
import sys
from unittest.mock import Mock

import pytest
from dan.ports.session import ManifestPorts
from dan.runtime.check_manifests import main


@pytest.mark.parametrize(
    "manifest, expected, names",
    [
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'lines = [{develop="develop-1.2.x",candidate="candidate-1.2.x"}, '
            '{develop="develop-1.3.x",candidate="candidate-1.3.x"}]\n',
            0, None, id="valid",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'lines = [{candidate="candidate-1.2.x"}]\n',
            1, None, id="no-develop",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'lines = [{develop="develop-1.2.x",candidate=["candidate-1.2.x","candidate-1.2.y"]}]\n',
            1, None, id="two-candidates-on-a-line",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'lines = [{develop="develop-1.2.x",candidate="candidate-1.2.x"}, '
            '{develop="develop-1.3.x",candidate="candidate-1.3.x"}, '
            '{develop="develop-1.4.x",candidate="candidate-1.4.x"}]\n',
            1, None, id="three-candidates",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.x"\n[branches]\n'
            'lines = [{develop="develop-1.x",candidate="candidate-1.x"}]\n',
            1, None, id="major-only-non-dan",
        ),
        pytest.param(
            'product = "dan"\nbase = "develop-1.x"\n[branches]\n'
            'lines = [{develop="develop-1.x",candidate="candidate-1.x"}]\n',
            0, None, id="major-only-dan",
        ),
        pytest.param(
            'product = "ting"\n[branches]\n'
            'lines = [{develop="develop-1.2.x",candidate="candidate-1.2.x"}]\n',
            1, None, id="base-absent",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop"\n[branches]\n'
            'lines = [{develop="develop-1.2.x",candidate="candidate-1.2.x"}]\n',
            1, None, id="base-differs",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'develop = "develop-9.9.x"\n'
            'lines = [{develop="develop-1.2.x",candidate="candidate-1.2.x"}]\n',
            1, None, id="flat-develop-differs",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'candidate = "candidate-9.9.x"\n'
            'lines = [{develop="develop-1.2.x",candidate="candidate-1.2.x"}]\n',
            1, None, id="flat-candidate-differs",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'develop = "develop-1.2.x"\ncandidate = "candidate-1.2.x"\n'
            'lines = [{develop="develop-1.2.x",candidate="candidate-1.2.x"}]\n',
            0, None, id="flat-keys-equal",
        ),
        pytest.param('product = "ting"\nbase = "develop"\n', 0, None, id="no-branches"),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[[branches.lines]]\n'
            'develop = "develop-1.2.x"\ncandidate = "candidate-1.2.x"\n',
            1, "branches.lines", id="lines-as-table-header",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches.lines]\n'
            'develop = "develop-1.2.x"\ncandidate = "candidate-1.2.x"\n',
            1, "branches.lines", id="lines-as-single-table-header",
        ),
        pytest.param(
            'product = "dan"\nbase = "develop-1.x"\n[branches]\n'
            'candidate = 5\n',
            1, "branches.candidate", id="non-string-flat-candidate-dan",
        ),
        pytest.param(
            'product = "ting"\nbase = "develop-1.2.x"\n[branches]\n'
            'lines = [{develop="develop-1.2.x",main="main"}]\n',
            1, "main", id="main-in-a-line",
        ),
    ],
)
def test_check_manifests_branches(shared_files, tmp_path, capsys, manifest, expected, names):
    folder = tmp_path / "teams"
    shared_files.ensure_folder(folder)
    shared_files.write_text(folder / "a.toml", manifest)
    ports = ManifestPorts(stdout=lambda: sys.stdout, files=shared_files, here=tmp_path / "bin", session_team=Mock(),
                          landing_team=Mock(), history_problem=Mock(return_value=None))
    assert main(ports, []) == expected
    output = capsys.readouterr().out
    assert ("a.toml (branches)" in output) == bool(expected)
    if names is not None:
        assert any(names in line for line in output.splitlines() if "FAIL a.toml (branches):" in line)
