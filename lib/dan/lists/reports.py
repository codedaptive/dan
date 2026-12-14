"""Bind the current session snapshot and its task directory to each list reader."""
from functools import partial

from dan.lists.exception_lines import exception_lines as exceptions
from dan.lists.milestone_lines import milestone_lines as milestones
from dan.model.team import TeamView
from dan.team.seat_list_ids import seat_list_ids


def _report(reader, team, now):
    view = TeamView(team.product, team.cfg, seat_list_ids(team))
    return reader(view, now, team.ports.files, team.ports.tasks)


exception_lines = partial(_report, exceptions)
milestone_lines = partial(_report, milestones)
