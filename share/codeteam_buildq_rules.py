"""Bind the existing share policies used by buildq and the other tools."""
import codeteam_hang
from codeteam_buildq_labels import buildq_labels
from codeteam_class_pick import class_pick
from codeteam_clean_settled_env import clean_settled_env
from codeteam_disk_free import disk_free_gib
from codeteam_job_port import job_port
from codeteam_order_trees import order_trees
from codeteam_pool_admits import pool_admits
from codeteam_prune_reused import prune_reused_trees
from codeteam_runner_down import runner_down_note
from codeteam_settled_env import settled_env
from codeteam_stale_target import sweep_stale_targets
from codeteam_startable import startable
from codeteam_team_counts import team_counts
from codeteam_team_slot import team_slot
from codeteam_tree_busy import tree_busy

from dan.buildq.dependencies import Rules


def queue_rules():
    return Rules(settled_env, buildq_labels, clean_settled_env, class_pick, pool_admits, tree_busy, team_slot, team_counts,
                 startable, job_port, codeteam_hang.settings, codeteam_hang.HangWatch, codeteam_hang.tree_cpu,
                 codeteam_hang.parse_process_table, disk_free_gib, runner_down_note, order_trees,
                 sweep_stale_targets, prune_reused_trees)
