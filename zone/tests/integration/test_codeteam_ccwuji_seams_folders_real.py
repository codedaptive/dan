"""Folder seams against a real ccwuji repository."""
import codeteam_jj as layer


def test_refresh_with(seam_repo):
    repo, config, git, ccwuji = seam_repo
    other, zone = repo.parent / "other", repo.parent / "zone"
    ccwuji(repo, "folder", "request", "b", "b1", str(other), "--paths", "b", "--actor", "test")
    (other / "b/partner").write_text("partner\n")
    ccwuji(other, "save", "partner")
    ccwuji(other, "join")
    ccwuji(repo, "folder", "zone", "a", str(zone), "--actor", "test")
    tip = git(repo, "git", "rev-parse", "zone/b")
    merge, partners = layer.refresh_with(zone, ("b",), config=config)
    assert merge
    assert partners == (("b", tip),)
    assert (zone / "b/partner").read_text() == "partner\n"
    assert layer.refresh_with(zone, config=config) == (None, ())
    assert not (zone / "b/partner").exists()


def test_release_folder(seam_repo):
    repo, config, _, ccwuji = seam_repo
    other, request = repo.parent / "other", repo.parent / "request"
    ccwuji(repo, "folder", "request", "b", "b1", str(other), "--paths", "b", "--actor", "test")
    (other / "b/partner").write_text("partner\n")
    ccwuji(other, "save", "partner")
    ccwuji(other, "join")
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--with", "b",
           "--actor", "test")
    assert layer.release_folder(request, config=config) == "released"
    assert layer.release_folder(request, config=config) == "not-on-partners"


def test_widen_and_narrow(seam_repo):
    repo, config, _, ccwuji = seam_repo
    request = repo.parent / "request"
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    before = ccwuji(repo, "stats")["total"]["needs"]
    assert layer.widen_for_run(request, ("b",), config=config) == ("b",)
    assert (request / "b/file").exists()
    assert layer.narrow_folder(request, config=config) == ("a",)
    assert not (request / "b/file").exists()
    assert ccwuji(repo, "stats")["total"]["needs"] == before
