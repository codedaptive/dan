# codechi:test zut
from types import SimpleNamespace

from dan.deck.collect.add_landing import add_landing
from dan.deck.collect.cache import Cache
from dan.fakes.files import FakeFiles
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


def test_add_landing():
    class Files(FakeFiles):
        def is_dir(self, path):
            try:
                return super().is_dir(path)
            except ValueError:
                return False

    files = Files(loop.root, clock=loop.clock, home=loop.files.home)
    ports = fake_deck(files=files)
    manifest = loop.root / "team.toml"
    files.write_text(manifest, 'worktree_root = "~nosuchuser\\u0000x"\n')
    assert files.read_manifest(manifest)["worktree_root"] == "~nosuchuser\0x"
    team = {"root": loop.root, "manifest": manifest}
    ctx = SimpleNamespace(cache=Cache(), queue_dirs=lambda: [])
    add_landing(ports, ctx, [team], {}, 1_800_000_000)
    assert "landing" not in team
