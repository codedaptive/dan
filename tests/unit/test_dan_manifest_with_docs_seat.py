# codechi:test zut
import pytest

from dan.manifest.with_docs_seat import with_docs_seat


@pytest.mark.parametrize(
    ("text", "name", "expected"),
    [
        pytest.param('team = "a"\n', 'dóc"s', 'team = "a"\n\n[[assistants]]\nname = "dóc\\"s"\nagent = "docs"\ntier = "design"\n\n[seats]\ndocs = "dóc\\"s"\n', id="no-seats"),
        pytest.param('[seats]\ndocs = "old"\n', 'new', '[seats]\ndocs = "old"\n', id="docs-already-present"),
        pytest.param('team = "a"\n\n[[assistants]]\nname = "Scribe"\nagent = "docs"\ntier = "design"\n', 'new', 'team = "a"\n\n[[assistants]]\nname = "Scribe"\nagent = "docs"\ntier = "design"\n', id="docs-assistant-present"),
        pytest.param('[seats]\ndocs = "Scribe"\n', 'Scribe', '[seats]\ndocs = "Scribe"\n\n[[assistants]]\nname = "Scribe"\nagent = "docs"\ntier = "design"\n', id="docs-seat-names-this"),
        pytest.param('[seats] # team\nlead = "a"\n', 'new', '[seats] # team\ndocs = "new"\nlead = "a"\n\n[[assistants]]\nname = "new"\nagent = "docs"\ntier = "design"\n', id="seats-header"),
        pytest.param('seats.one = "a"\nseats.two = "b"\n', 'new', 'seats.one = "a"\nseats.two = "b"\nseats.docs = "new"\n\n[[assistants]]\nname = "new"\nagent = "docs"\ntier = "design"\n', id="dotted-last-match"),
        pytest.param('seats = { lead = "a" }\n', 'new', 'seats = { docs = "new", lead = "a" }\n\n[[assistants]]\nname = "new"\nagent = "docs"\ntier = "design"\n', id="inline-table"),
        pytest.param('seats = {}\n', 'new', 'seats = { docs = "new" }\n\n[[assistants]]\nname = "new"\nagent = "docs"\ntier = "design"\n', id="empty-inline-table"),
    ],
)
def test_with_docs_seat(text, name, expected):
    assert with_docs_seat(text, name) == expected


@pytest.mark.parametrize(
    "text",
    [pytest.param('"seats".lead = "a"\n', id="no-valid-placement")],
)
def test_with_docs_seat_errors(text):
    with pytest.raises(ValueError, match="^Cannot insert docs into the manifest's seats table$"):
        with_docs_seat(text, "new")
