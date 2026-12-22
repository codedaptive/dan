# codechi:test zit
import re
from pathlib import Path

import pytest


ROLES = Path(__file__).resolve().parents[3] / "roles"
NAMES = re.compile(r"\b(?:Bob|Skippy|Simms|Jennifer|Bilby|Smythe|Frey|Reed|Adams|Kinsta|minillm|omega|alphallm|gammaai|tessera|tatertot|aimodel|moot(?!\s+note)|Kong|Nagatha|Perkins)\b", re.IGNORECASE)


@pytest.mark.parametrize("template", sorted(ROLES.rglob("*.md")), ids=lambda path: str(path.relative_to(ROLES)))
def test_role_templates_name_no_one(template):
    text = re.sub(r"\{\{.*?\}\}", "", template.read_text(), flags=re.DOTALL)
    assert not NAMES.search(text)
