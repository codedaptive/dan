# codechi:test zut
import pytest

from dan.runtime.covering_lane import drop_covered, say_covered


@pytest.mark.parametrize("name,lanes,specs,expected", [
    pytest.param("SQLCipher", {
        "PersistenceKit": {"path": "packages/kits/PersistenceKit", "owns": ["packages/libs/SQLCipher"]},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": []},
    }, [{"glob": "packages/libs/*"}], {"SQLCipher": "PersistenceKit"}, id="covered-by-owns"),
    pytest.param("SQLCipher", {
        "PersistenceKit": {"path": "packages/kits/PersistenceKit", "owns": ["packages/libs"]},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": []},
    }, [{"glob": "packages/libs/*"}], {"SQLCipher": "PersistenceKit"}, id="covered-by-owns-parent"),
    pytest.param("SQLCipher", {
        "PersistenceKit": {"path": "packages/kits/PersistenceKit", "owns": ["packages/libs/*"]},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": []},
    }, [{"glob": "packages/libs/*"}], {"SQLCipher": "PersistenceKit"}, id="covered-by-owns-glob"),
    pytest.param("SQLCipher", {
        "libraries": {"path": "packages/libs", "owns": []},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": []},
    }, [{"glob": "packages/libs/*"}], {"SQLCipher": "libraries"}, id="covered-by-lane-path"),
    pytest.param("SQLCipher", {
        "libraries": {"path": "packages/libs", "owns": []},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": ["packages/libs"]},
    }, [{"glob": "packages/libs/*", "owns": ["packages/libs"]}],
        {"SQLCipher": "libraries"}, id="covered-by-lane-path-inherited-glob"),
    pytest.param("SQLCipher", {
        "PersistenceKit": {"path": "packages/kits/PersistenceKit", "owns": []},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": []},
    }, [{"glob": "packages/libs/*"}], {}, id="uncovered"),
    pytest.param("SQLCipher", {
        "Other": {"path": "packages/libs/Other", "owns": ["packages/libs"]},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": ["packages/libs"]},
    }, [{"glob": "packages/libs/*", "owns": ["packages/libs"]}], {}, id="sibling-same-spec-owns"),
    pytest.param("SQLCipher", {
        "PersistenceKit": {"path": "packages/kits/PersistenceKit", "owns": ["packages/libs/SQLCipher"]},
        "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": []},
    }, [{"name": "SQLCipher", "path": "packages/libs/SQLCipher"}], {}, id="path-spec-lane-covered"),
])
def test_drop_covered(name, lanes, specs, expected):
    assert drop_covered([name], lanes, specs) == expected


@pytest.mark.parametrize("covered,expected", [
    pytest.param({"SQLCipher": "PersistenceKit", "Other": "libraries"}, [
        "lanes: SQLCipher is covered by lane PersistenceKit; not added",
        "lanes: Other is covered by lane libraries; not added",
    ], id="two-entries"),
    pytest.param({}, [], id="empty"),
])
def test_say_covered(covered, expected):
    lines = []
    say_covered(covered, lines.append)
    assert lines == expected
