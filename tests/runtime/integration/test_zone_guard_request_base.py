# codechi:test zit
import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.request_base import request_base
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("record,uses_base", [
    pytest.param('{"kind":"request","zone":"zone"}', True, id="no-base"),
    pytest.param('{"kind":"request","zone":"zone","base":"BASE"}', "recorded", id="valid-base"),
    pytest.param('{"kind":"request","zone":"zone","base":null}', False, id="null-base"),
    pytest.param('{"kind":"request","zone":"zone","base":"abc"}', False, id="invalid-base"),
    pytest.param('[]', False, id="non-object"),
    pytest.param('{broken', False, id="invalid-json"),
    pytest.param(None, False, id="missing-record"),
    pytest.param('{"zone":"zone","base":"BASE"}', False, id="missing-kind"),
    pytest.param('{"kind":"other","zone":"zone","base":"BASE"}', False, id="invalid-kind"),
    pytest.param('{"kind":"request","base":"BASE"}', False, id="missing-zone"),
    pytest.param('{"kind":"request","zone":"zone","work_order_paths":[1],"base":"BASE"}',
                 False, id="invalid-path-list"),
    pytest.param('{"kind":"request","zone":"zone","base":"BASE","x":'
                 + '[' * 1_000_000 + ']' * 1_000_000 + '}', False, id="deeply-nested"),
])
def test_request_base(request_tree, record, uses_base):
    tree = request_tree
    base = tree.base
    if uses_base == "recorded":
        tree.change("zone/schema.json", "new request commit\n")
        base = tree.commit(tree.work, "request commit")
    if record is None:
        tree.files.remove(tree.record)
    else:
        tree.put(tree.record, record.replace("BASE", base))
    inputs = hook_inputs(tree.env, cwd=tree.work)
    inputs["ports"] = tree.ports
    assert request_base(Session(**inputs), tree.root) == (base if uses_base else None)
