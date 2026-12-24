# codechi:test zut
import pytest

from dan.patrol.layout_drift import layout_drift


LAYOUT = '''top = ["lib", "docs", "README.md"]

[[root]]
path = "lib/app"
sources = ["*.py", "**/*.py"]
tests = ["test_*.py"]
'''


@pytest.mark.parametrize(
    "text,tracked,untracked,expected",
    [
        (LAYOUT, ["stray.txt"], {}, [
            "stray.txt: tracked on develop, outside the layout (top); allowed: top: lib, docs, README.md"
        ]),
        (LAYOUT, ["lib/app/notes.txt"], {}, [
            "lib/app/notes.txt: tracked on develop, outside the layout (root); allowed: root lib/app: "
            "sources: *.py, **/*.py; tests: test_*.py"
        ]),
        (LAYOUT, ["docs/notes.txt"], {}, [
            "docs/notes.txt: tracked on develop, outside the layout (root); allowed: top: lib, docs, README.md"
        ]),
        (LAYOUT, [], {"beta": ["z.tmp", "a.tmp"], "alpha": ["b.tmp"]}, [
            "b.tmp: untracked in alpha, outside the layout (top); allowed: top: lib, docs, README.md",
            "a.tmp: untracked in beta, outside the layout (top); allowed: top: lib, docs, README.md",
            "z.tmp: untracked in beta, outside the layout (top); allowed: top: lib, docs, README.md",
        ]),
        (LAYOUT, ["README.md", "lib/app/main.py"], {"alpha": ["lib/app/test_main.py"]}, []),
        (LAYOUT, ["z.txt", "a.txt"], {"alpha": ["b.tmp"]}, [
            "a.txt: tracked on develop, outside the layout (top); allowed: top: lib, docs, README.md",
            "z.txt: tracked on develop, outside the layout (top); allowed: top: lib, docs, README.md",
            "b.tmp: untracked in alpha, outside the layout (top); allowed: top: lib, docs, README.md",
        ]),
    ],
    ids=["outside-top", "outside-root", "uncovered-top", "lane-order", "inside", "tracked-order"],
)
def test_layout_drift(text, tracked, untracked, expected):
    assert layout_drift(text, "develop", tracked, untracked) == expected
