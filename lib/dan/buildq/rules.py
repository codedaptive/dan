"""Bind the policies used by buildq and the other tools."""
from functools import partial
from dan.buildq.admission import busy_teams, class_pick, pool_admits, pool_totals, team_counts, team_slot
from dan.buildq.artifacts import order_trees
from dan.buildq.capacity import disk_free_gib
from dan.buildq.dependencies import Rules
from dan.buildq.job_port import job_port
from dan.buildq.process_table import tree_cpu
from dan.buildq.prune import prune_reused_trees
from dan.buildq.settlement import clean_settled_env, runner_down_note, settled_env
from dan.buildq.targets import sweep_stale_targets
from dan.paths.worktree import startable, tree_busy
from dan.timefmt.hang import HangWatch, settings


def queue_rules():
    return Rules(
        settled_env=settled_env,
        clean_settled_env=clean_settled_env,
        class_pick=class_pick,
        pool_admits=pool_admits,
        tree_busy=tree_busy,
        team_slot=team_slot,
        team_counts=team_counts,
        startable=startable,
        job_port=partial(job_port, cache={}),
        settings=settings,
        watch=HangWatch,
        tree_cpu=tree_cpu,
        free_gib=disk_free_gib,
        runner_down_note=runner_down_note,
        order_trees=order_trees,
        sweep_stale_targets=sweep_stale_targets,
        prune_reused_trees=prune_reused_trees,
        pool_totals=pool_totals,
        busy_teams=busy_teams,
    )
