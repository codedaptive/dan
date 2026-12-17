# codechi:test rit

from dan.team.task_list_env import milestones_list_id


def test_milestones_list_id_uses_product_name():
    assert milestones_list_id("mortar") == "mortar-milestones"
    assert milestones_list_id("codeteam-jj") == "codeteam-jj-milestones"
