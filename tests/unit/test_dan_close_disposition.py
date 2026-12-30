from dataclasses import FrozenInstanceError

import pytest


@pytest.mark.parametrize("kind,error,kept,valid", [
    pytest.param("removed", "", (), True, id="removed"),
    pytest.param("kept", "", ("local.txt", "scratch.db"), True, id="kept-in-order"),
    pytest.param("clean-failed", "busy", (), True, id="clean-failed"),
    pytest.param("kept", "", (), False, id="kept-needs-entries"),
    pytest.param("clean-failed", "", (), False, id="clean-failed-needs-error"),
    pytest.param("removed", "busy", (), False, id="removed-rejects-error"),
    pytest.param("kept", "busy", ("local.txt",), False, id="kept-rejects-error"),
    pytest.param("removed", "", ("local.txt",), False, id="removed-rejects-kept"),
    pytest.param("clean-failed", "busy", ("local.txt",), False, id="clean-failed-rejects-kept"),
    pytest.param("other", "", (), False, id="unknown-kind"),
    pytest.param("kept", "", ["local.txt"], False, id="kept-refuses-list"),
])
def test_close_disposition(kind, error, kept, valid):
    from dan.model.close_disposition import CloseDisposition

    if not valid:
        with pytest.raises(ValueError):
            CloseDisposition(kind, error, kept)
        return
    disposition = CloseDisposition(kind, error, kept)
    assert (disposition.kind, disposition.error, disposition.kept) == (kind, error, kept)
    if kind == "removed":
        assert CloseDisposition("removed") == disposition
    if kind == "clean-failed":
        assert CloseDisposition("clean-failed", "busy") == disposition
    with pytest.raises(FrozenInstanceError):
        disposition.kind = "removed"
