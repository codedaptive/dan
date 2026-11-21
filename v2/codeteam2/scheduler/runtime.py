"""Runtime: a team's sessions in herdr, and the loop that runs them. Each method lives in its runtime_<method>.py
file and is bound here, so Runtime.<method>, patch.object(Runtime, ...) and subclasses see one class."""
from . import (runtime_alert, runtime_backup, runtime_backup_branches, runtime_check_api_error,
               runtime_close_exited_pane, runtime_deliver, runtime_disk_watch, runtime_ingest_v1_inboxes, runtime_init,
               runtime_layout, runtime_observe, runtime_patrol, runtime_put_back_startup_mail, runtime_redeliver,
               runtime_refresh_idle, runtime_reload, runtime_run, runtime_screen_hold, runtime_show_in_herdr,
               runtime_start, runtime_stop, runtime_tick, runtime_transcript)


class Runtime:
    __init__ = runtime_init.__init__

    # layout
    workspace = runtime_layout.workspace
    tab_of = runtime_layout.tab_of
    tab_id = runtime_layout.tab_id
    panes_by_label = runtime_layout.panes_by_label
    ensure_pane = runtime_layout.ensure_pane
    ensure_daemon_pane = runtime_layout.ensure_daemon_pane

    # state
    _read_observation = runtime_observe._read_observation
    observe = runtime_observe.observe
    _waits = runtime_observe._waits

    # actions
    ensure_lane_rendered = runtime_start.ensure_lane_rendered
    start = runtime_start.start
    screen = runtime_screen_hold.screen
    screen_hold = runtime_screen_hold.screen_hold
    stop = runtime_stop.stop
    confirm_exit = runtime_stop.confirm_exit
    transcript = runtime_transcript.transcript
    between_turns = runtime_transcript.between_turns
    prompt_ran = runtime_transcript.prompt_ran
    refresh_idle = runtime_refresh_idle.refresh_idle
    message_text = runtime_deliver.message_text
    deliver = runtime_deliver.deliver
    redeliver = runtime_redeliver.redeliver
    starve = runtime_alert.starve
    alert = runtime_alert.alert
    ingest_v1_inboxes = runtime_ingest_v1_inboxes.ingest_v1_inboxes

    # the loop
    _close_exited_pane = runtime_close_exited_pane._close_exited_pane
    _put_back_startup_mail = runtime_put_back_startup_mail._put_back_startup_mail
    tick = runtime_tick.tick
    check_api_error = runtime_check_api_error.check_api_error
    backup_branches = runtime_backup_branches.backup_branches
    _mirrorable = staticmethod(runtime_backup_branches._mirrorable)
    PUSH_THEN_SWEEP = runtime_backup.PUSH_THEN_SWEEP
    backup = runtime_backup.backup
    patrol = runtime_patrol.patrol
    disk_watch = runtime_disk_watch.disk_watch
    show_in_herdr = runtime_show_in_herdr.show_in_herdr
    manifest_mtime = runtime_reload.manifest_mtime
    reload = runtime_reload.reload
    loop_alive = runtime_run.loop_alive
    run = runtime_run.run
