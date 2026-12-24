from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.folders.remove_owned_folder import remove_owned_folder
from dan.model.errors import JjError
from dan.model.git import Worktree


@pytest.mark.parametrize('state', ['missing', 'wrong-branch', 'owned'])
def test_remove_owned_folder(state):
    repo = Path('/repo')
    tree = Path('/wo/web/X')
    trees = [Worktree('/wo/app/X', '', 'refs/heads/req/app/rwt-X')]
    if state != 'missing':
        name = 'other' if state == 'wrong-branch' else 'rwt-X'
        trees.append(Worktree(str(tree), '', f'refs/heads/req/web/{name}'))
    remove = Mock()
    ports = SimpleNamespace(files=SimpleNamespace(resolve=lambda path: path),
                            git_history=SimpleNamespace(worktrees=lambda repo: trees),
                            history=SimpleNamespace(wuji=SimpleNamespace(remove=remove)))
    if state == 'wrong-branch':
        with pytest.raises(JjError) as error:
            remove_owned_folder(ports, repo, tree, 'web', 'rwt-X')
        for token in ('/wo/web/X', 'refs/heads/req/web/other', 'refs/heads/req/web/rwt-X'):
            assert token in str(error.value)
    else:
        assert remove_owned_folder(ports, repo, tree, 'web', 'rwt-X') is (state == 'owned')
    if state == 'owned':
        remove.assert_called_once_with(repo, tree)
    else:
        remove.assert_not_called()
