import pytest

from dan.fakes.wuji import FakeWuji


@pytest.fixture
def joined_partnered(configured):
    w, repo, write = configured
    zone = repo.parent / "zone"
    w.zone_folder(repo, "b", zone)
    write(zone, "b/file", "partner")
    w.commit_files(zone, ("b/file",), "partner")
    folder = repo.parent / "partnered"
    w.request_folder(repo, "a", "r", folder, ("a",), partners=("b",))
    write(folder, "a/file", "request")
    w.save(folder, ("a/file",), "save request")
    zone_before = w.request_folder(repo, "a", "plain", repo.parent / "plain", ("a",))["base"]
    assert w.join(folder, ("b",))["outcome"] == "joined"
    return w, folder, zone_before


@pytest.fixture
def checkout_text(configured):
    w, _, _ = configured
    if isinstance(w, FakeWuji):
        if not w.git:
            return None
        return lambda folder: {name: data.decode() for name, data in w.git.working(folder).files.items()}
    return lambda folder: {str(path.relative_to(folder)): path.read_text() for path in folder.rglob("*")
                           if path.is_file() and ".git" not in path.relative_to(folder).parts}
