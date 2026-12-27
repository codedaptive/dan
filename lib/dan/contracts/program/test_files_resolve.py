import pytest


@pytest.fixture
def link_tree(files, record_folder, make_link):
    def seed(folders, links):
        for folder in folders:
            files.ensure_folder(record_folder / folder)
        for link, target in links:
            make_link(record_folder / link, record_folder / target)

    return seed
