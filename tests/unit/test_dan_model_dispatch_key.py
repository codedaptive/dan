import pytest

from dan.model.dispatch_key import dispatch_key


@pytest.mark.parametrize(
    "order, revision, other_order, other_revision, relation",
    [
        ("order", "revision", "order", "revision", "equal"),
        ("order", "revision", "other", "revision", "different"),
        ("order", "revision", "order", "other", "different"),
        ("ab", "c", "a", "bc", "different"),
        ("a:b", "c", "a", "b:c", "different"),
        ("a/b", "c", "a", "b/c", "different"),
        ("", "revision", "order", "revision", "invalid"),
        ("order", "", "order", "revision", "invalid"),
        ("", "", "order", "revision", "invalid"),
    ],
    ids=["stable", "order", "revision", "concatenation", "colon", "slash", "empty-order", "empty-revision", "both-empty"],
)
def test_dispatch_key(order, revision, other_order, other_revision, relation):
    if relation == "invalid":
        with pytest.raises(ValueError):
            dispatch_key(order, revision)
        return
    key = dispatch_key(order, revision)
    assert isinstance(key, str)
    assert (key == dispatch_key(other_order, other_revision)) is (relation == "equal")
