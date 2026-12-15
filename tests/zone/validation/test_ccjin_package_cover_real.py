"""An unproven package check must run even when a sibling package is outside the checkout."""
from dan.fakes.ccjin import Check
from dan.zone.ccjin_all_proven import ccjin_all_proven


def test_unproven_package(fake_team_template):
    repo = fake_team_template()
    p = repo.ports
    p.jin.declared["pkg-test"] = Check(("pkg", "sibling"), lambda files: "sibling/lib.rs" in files)
    assert not p.files.exists(repo.root / "sibling")
    assert not ccjin_all_proven(repo.root, "pkg", ports=p)
    assert not p.files.exists(repo.root / "sibling")
