import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.milestones_list_id import milestones_list_id


def test_milestones_list_id_uses_product_name():
    assert milestones_list_id("mortar") == "mortar-milestones"
    assert milestones_list_id("codeteam-jj") == "codeteam-jj-milestones"
