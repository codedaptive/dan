"""Runtime binds the team's herdr loop methods from runtime_<method>.py.
Shared helpers may live in their own scheduler module."""
from . import (
    runtime_alert,
    runtime_api_retry,
    runtime_api_stall,
    runtime_backup,
    runtime_backup_branches,
    runtime_between_turns,
    runtime_check_api_error,
    runtime_close_exited_pane,
    runtime_confirm_exit,
    runtime_deliver,
    runtime_disk_watch,
    runtime_docs,
    runtime_docs_review,
    runtime_ensure_daemon_pane,
    runtime_ensure_lane_rendered,
    runtime_ensure_pane,
    runtime_forward_retry,
    runtime_hung_helpers,
    runtime_idle_clear,
    runtime_ingest_v1_inboxes,
    runtime_init,
    runtime_leave_view,
    runtime_loop_alive,
    runtime_manifest_mtime,
    runtime_message_text,
    runtime_observe,
    runtime_panes_by_label,
    runtime_patrol,
    runtime_permission_no,
    runtime_prompt_ran,
    runtime_put_back_startup_mail,
    runtime_record_turn,
    runtime_redeliver,
    runtime_refresh_at_point,
    runtime_refresh_idle,
    runtime_regroup,
    runtime_reload,
    runtime_run,
    runtime_screen,
    runtime_screen_hold,
    runtime_seat_keys,
    runtime_show_in_herdr,
    runtime_start,
    runtime_starve,
    runtime_stop,
    runtime_tab_id,
    runtime_tab_of,
    runtime_tick,
    runtime_timed_wake,
    runtime_transcript,
    runtime_waits,
    runtime_workspace,
)


class Runtime:
    __init__ = runtime_init.__init__

    workspace = runtime_workspace.workspace
    regroup = runtime_regroup.regroup
    tab_of = runtime_tab_of.tab_of
    tab_id = runtime_tab_id.tab_id
    panes_by_label = runtime_panes_by_label.panes_by_label
    ensure_pane = runtime_ensure_pane.ensure_pane
    ensure_daemon_pane = runtime_ensure_daemon_pane.ensure_daemon_pane

    # state
    _read_observation = runtime_observe._read_observation
    observe = runtime_observe.observe
    _waits = runtime_waits._waits

    ensure_lane_rendered = runtime_ensure_lane_rendered.ensure_lane_rendered
    start = runtime_start.start
    screen = runtime_screen.screen
    screen_hold = runtime_screen_hold.screen_hold
    permission_no = runtime_permission_no.permission_no
    leave_view = runtime_leave_view.leave_view
    stop = runtime_stop.stop
    retry_exit = runtime_stop.retry_exit
    confirm_exit = runtime_confirm_exit.confirm_exit
    seat_keys = runtime_seat_keys.seat_keys
    draft_held = runtime_seat_keys.draft_held
    transcript = runtime_transcript.transcript
    between_turns = runtime_between_turns.between_turns
    prompt_ran = runtime_prompt_ran.prompt_ran
    refresh_idle = runtime_refresh_idle.refresh_idle
    refresh_at_point = runtime_refresh_at_point.refresh_at_point
    idle_clear = runtime_idle_clear.idle_clear
    message_text = runtime_message_text.message_text
    deliver = runtime_deliver.deliver
    redeliver = runtime_redeliver.redeliver
    starve = runtime_starve.starve
    alert = runtime_alert.alert
    ingest_v1_inboxes = runtime_ingest_v1_inboxes.ingest_v1_inboxes

    _close_exited_pane = runtime_close_exited_pane._close_exited_pane
    _put_back_startup_mail = runtime_put_back_startup_mail._put_back_startup_mail
    tick = runtime_tick.tick
    check_api_error = runtime_check_api_error.check_api_error
    record_turn = runtime_record_turn.record_turn
    api_retry = runtime_api_retry.api_retry
    api_stall = runtime_api_stall.api_stall
    hung_helpers = runtime_hung_helpers.hung_helpers
    backup_branches = runtime_backup_branches.backup_branches
    backup = runtime_backup.backup
    docs = runtime_docs.docs
    docs_review = runtime_docs_review.docs_review
    timed_wake = runtime_timed_wake.timed_wake
    forward_retry = runtime_forward_retry.forward_retry
    patrol = runtime_patrol.patrol
    disk_watch = runtime_disk_watch.disk_watch
    show_in_herdr = runtime_show_in_herdr.show_in_herdr
    manifest_mtime = runtime_manifest_mtime.manifest_mtime
    reload = runtime_reload.reload
    loop_alive = runtime_loop_alive.loop_alive
    run = runtime_run.run
