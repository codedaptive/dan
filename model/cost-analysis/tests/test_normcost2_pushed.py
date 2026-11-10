"""Gates for normcost2's per-feature figures under settled S-2 (team/settled.md, S-2): first-time-right and the
clean-pass cost cover pushed tasks only; a pushed task with no change-reviewer run is its own count; unpushed
tasks are a count and their spend.

Vectors V1-V10 cover the S-2 rules in normcost2's module docstring (team/settled.md, S-2). runs and push dicts
are built by hand in the shapes main() builds them; verdict_of and report_of are dict-lookup stubs, so no real
transcript is read. first_verdict reads small jsonl files written in tmp_path. V11 drives main() end to end on
transcripts and a general.log written in tmp_path, with P, HERE and HOME pointed there.

All task times sit in window C (2026-10-28T23:34 to 2026-10-29T07:55 local), offsets in seconds from BASE.
"""
import datetime
import importlib.util
import json
import os
import time

import pytest

# The real clock belongs in the integration group.
integration = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="integration: real clock; set CODETEAM_TEST_GROUP=integration",
)

ZONE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NORMCOST2 = os.path.join(ZONE, "normcost2.py")
C_NAME = "C full Opus (23:34-07:55)"
A_NAME = "A old roster (10-28 13:19-16:49)"


def _load(name, path):
    # Loaded per fixture, not at collection, so a missing or broken file fails each test on its own.
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def nc():
    return _load("normcost2_pushed_under_test", NORMCOST2)


@pytest.fixture(scope="module")
def BASE(nc):
    return nc.T("2026-10-29T01:00")


# ---------- builders

def _run(runs, sid, aid, at, first, last, calls, parent=None, lane="ln", task="t"):
    # f follows the transcript layout main() reads: .../<sid>/subagents/agent-<aid>.jsonl (sid = split("/")[-3]).
    f = f"/fake/{sid}/subagents/agent-{aid}.jsonl"
    runs[(sid, aid)] = dict(f=f, at=at, parent=parent, first=first, last=last, calls=list(calls), lane=lane, task=task)
    return f


class World:
    """One hand-built runs/push set with the stubs' lookup tables."""
    def __init__(self):
        self.runs, self.push, self.verdicts, self.reports = {}, {}, {}, {}

    def verdict_of(self, f):
        return self.verdicts.get(f, (None, None, 0))

    def report_of(self, f):
        return self.reports.get(f)

    def rows(self, nc):
        return nc.task_rows(self.runs, self.push, verdict_of=self.verdict_of, report_of=self.report_of)


def _row(rows, task, lane="ln"):
    hit = [r for r in rows if r["lane"] == lane and r["task"] == task]
    assert len(hit) == 1, f"expected one row for {lane}/{task}, got {hit}"
    return hit[0]


def add_v1(w, B):
    """V1: lead + coder, no reviewer, pushed after the lead's start. total 3.00."""
    s, t = "s1", "unreviewed"
    lf = _run(w.runs, s, "lead", "request-lead", B, B + 600, [(B + 10, 1.0)], task=t)
    _run(w.runs, s, "cod", "port-coder-1", B + 100, B + 200, [(B + 110, 2.0)], parent="lead", task=t)
    w.reports[lf] = "STATUS: complete"
    w.push[("ln", t)] = [B + 1000]
    return t


def add_v2(w, B):
    """V2: reviewed PASS, finished, never pushed. total 1.50."""
    s, t = "s2", "unpushed"
    lf = _run(w.runs, s, "lead", "request-lead", B, B + 600, [(B + 10, 1.0)], task=t)
    rf = _run(w.runs, s, "rev", "change-reviewer", B + 200, B + 300, [(B + 210, 0.5)], parent="lead", task=t)
    w.verdicts[rf] = ("PASS", B + 290, 1)
    w.reports[lf] = "STATUS: complete"
    return t


def add_v3(w, B):
    """V3: coder before the review, reviewer PASS, lead calls after; pushed.
    norm = lead 1.00 (B+10) + coder 2.00 + reviewer 1.00 = 4.00. The lead's 0.25 at B+295 falls after the
    reviewer's t_report (B+290) though before its last line (B+300), so the cut at t_report leaves it out.
    total = 4.00 + 0.25 + 0.50 = 4.75."""
    s, t = "s3", "cleanpass"
    lf = _run(w.runs, s, "lead", "request-lead", B, B + 600, [(B + 10, 1.0), (B + 295, 0.25), (B + 500, 0.5)], task=t)
    _run(w.runs, s, "cod", "port-coder-1", B + 100, B + 150, [(B + 110, 2.0)], parent="lead", task=t)
    rf = _run(w.runs, s, "rev", "change-reviewer", B + 200, B + 300, [(B + 210, 1.0)], parent="lead", task=t)
    w.verdicts[rf] = ("PASS", B + 290, 1)
    w.reports[lf] = "STATUS: complete"
    w.push[("ln", t)] = [B + 1000]
    return t


def add_v4(w, B):
    """V4: reviewer FAIL, rework coder after it, second reviewer PASS; pushed.
    norm = 1.00 + 2.00 + 1.00 = 4.00; total = 4.00 + coder2 3.00 + reviewer2 1.00 + lead 1.25 = 9.25."""
    s, t = "s4", "reworked"
    lf = _run(w.runs, s, "lead", "request-lead", B, B + 900, [(B + 10, 1.0), (B + 700, 1.25)], task=t)
    _run(w.runs, s, "cod1", "port-coder-1", B + 100, B + 150, [(B + 110, 2.0)], parent="lead", task=t)
    r1 = _run(w.runs, s, "rev1", "change-reviewer", B + 200, B + 300, [(B + 210, 1.0)], parent="lead", task=t)
    _run(w.runs, s, "cod2", "port-coder-2", B + 400, B + 450, [(B + 410, 3.0)], parent="lead", task=t)
    r2 = _run(w.runs, s, "rev2", "change-reviewer", B + 500, B + 600, [(B + 510, 1.0)], parent="lead", task=t)
    w.verdicts[r1] = ("FAIL", B + 290, 1)
    w.verdicts[r2] = ("PASS", B + 590, 1)
    w.reports[lf] = "STATUS: complete"
    w.push[("ln", t)] = [B + 1000]
    return t


def _reviewed_task(w, B, s, t, verdict="PASS", n_reports=1, push_at=1000):
    """Lead + coder + one reviewer with the given verdict; pushed at B+push_at unless push_at is None."""
    lf = _run(w.runs, s, "lead", "request-lead", B, B + 600, [(B + 10, 1.0)], task=t)
    _run(w.runs, s, "cod", "port-coder-1", B + 100, B + 150, [(B + 110, 2.0)], parent="lead", task=t)
    rf = _run(w.runs, s, "rev", "change-reviewer", B + 200, B + 300, [(B + 210, 1.0)], parent="lead", task=t)
    w.verdicts[rf] = (verdict, B + 290, n_reports)
    w.reports[lf] = "STATUS: complete"
    if push_at is not None:
        w.push[("ln", t)] = [B + push_at]
    return lf, rf


# ---------- task_rows (V1-V7)

def test_v1_pushed_unreviewed_is_not_first_time_right(nc, BASE):
    w = World(); t = add_v1(w, BASE)
    r = _row(w.rows(nc), t)
    assert r["win"] == C_NAME
    assert r["pushed"] is True and r["finished"] is True
    assert r["reviews"] == 0 and r["reviewed"] is False
    assert r["verdict"] is None
    assert r["ftr"] is False
    assert r["total"] == pytest.approx(3.0)


def test_v2_unpushed_finished_task(nc, BASE):
    w = World(); t = add_v2(w, BASE)
    r = _row(w.rows(nc), t)
    assert r["finished"] is True and r["pushed"] is False
    assert r["reviewed"] is True and r["verdict"] == "PASS"
    assert r["total"] == pytest.approx(1.5)


def test_v3_first_review_pass_is_first_time_right(nc, BASE):
    w = World(); t = add_v3(w, BASE)
    r = _row(w.rows(nc), t)
    assert r["pushed"] is True and r["reviewed"] is True and r["reviews"] == 1
    assert r["verdict"] == "PASS"
    assert r["rework"] is False
    assert r["ftr"] is True
    assert r["attempts"] == 1
    # The cut is the first review's t_report: the lead call between t_report and the review's last line is redo.
    assert r["norm"] == pytest.approx(4.0)
    assert r["total"] == pytest.approx(4.75)


def test_v3_cut_falls_back_to_review_last_without_report(nc, BASE):
    # No report found in the first review (verdict_of -> (None, None, 0)): cut = its "last" (B+300), so the lead's
    # 0.25 at B+295 is first pass.
    w = World(); t = add_v3(w, BASE)
    rf = w.runs[("s3", "rev")]["f"]
    w.verdicts[rf] = (None, None, 0)
    r = _row(w.rows(nc), t)
    assert r["norm"] == pytest.approx(4.25)
    assert r["verdict"] is None and r["ftr"] is False


def test_v4_fail_then_rework_is_not_first_time_right(nc, BASE):
    w = World(); t = add_v4(w, BASE)
    r = _row(w.rows(nc), t)
    assert r["verdict"] == "FAIL"
    assert r["reviews"] == 2
    assert r["rework"] is True
    assert r["ftr"] is False
    assert r["norm"] == pytest.approx(4.0)
    assert r["total"] == pytest.approx(9.25)


def test_v4_resumed_first_review_with_two_reports_is_rework(nc, BASE):
    # A change-reviewer resumed after rework holds two reports in one transcript: n_reports > 1 is rework,
    # even when its first verdict passed.
    w = World()
    _reviewed_task(w, BASE, "s4b", "resumed", verdict="PASS", n_reports=2)
    r = _row(w.rows(nc), "resumed")
    assert r["verdict"] == "PASS"
    assert r["rework"] is True and r["ftr"] is False


def test_v4_resumed_first_review_calls_after_first_report_are_redo(nc, BASE):
    # Lead $1; first reviewer $1 before its first report (FAIL at B+290), then resumed: $3 after it, then PASS.
    # The reviewer's $3 after the cut is redo: norm = 1 + 1 = 2, total = 5.
    w = World()
    _run(w.runs, "s4c", "lead", "request-lead", BASE, BASE + 600, [(BASE + 10, 1.0)], task="resumed-spend")
    rf = _run(w.runs, "s4c", "rev", "change-reviewer", BASE + 200, BASE + 500, [(BASE + 210, 1.0), (BASE + 400, 3.0)],
              parent="lead", task="resumed-spend")
    w.verdicts[rf] = ("FAIL", BASE + 290, 2)
    r = _row(w.rows(nc), "resumed-spend")
    assert r["norm"] == pytest.approx(2.0)
    assert r["total"] == pytest.approx(5.0)
    assert r["rework"] is True and r["ftr"] is False


def test_v5_pass_with_findings_then_coder_is_not_first_time_right(nc, BASE):
    w = World()
    _reviewed_task(w, BASE, "s5a", "pwf-coder", verdict="PASS WITH FINDINGS")
    _run(w.runs, "s5a", "cod2", "mechanical-coder-1", BASE + 400, BASE + 450, [(BASE + 410, 0.5)],
         parent="lead", task="pwf-coder")
    r = _row(w.rows(nc), "pwf-coder")
    assert r["verdict"] == "PASS WITH FINDINGS"
    assert r["rework"] is True and r["ftr"] is False


def test_v5_pass_with_findings_alone_is_first_time_right(nc, BASE):
    w = World()
    _reviewed_task(w, BASE, "s5b", "pwf-clean", verdict="PASS WITH FINDINGS")
    r = _row(w.rows(nc), "pwf-clean")
    assert r["verdict"] == "PASS WITH FINDINGS"
    assert r["rework"] is False and r["ftr"] is True


def test_v6_pass_then_second_lead_attempt_is_not_first_time_right(nc, BASE):
    w = World()
    _reviewed_task(w, BASE, "s6a", "relaunched", verdict="PASS")
    lf2 = _run(w.runs, "s6b", "lead", "request-lead", BASE + 2000, BASE + 2600, [(BASE + 2010, 1.0)],
               task="relaunched")
    w.reports[lf2] = "STATUS: complete"
    r = _row(w.rows(nc), "relaunched")
    assert r["attempts"] == 2
    assert r["verdict"] == "PASS"
    assert r["rework"] is True and r["ftr"] is False
    assert r["finished"] is True


def test_v6_finished_follows_last_lead_attempt(nc, BASE):
    # finished = report_of(last lead attempt's f): the first attempt's report does not count.
    w = World()
    _reviewed_task(w, BASE, "s6c", "lastless", verdict="PASS")
    _run(w.runs, "s6d", "lead", "request-lead", BASE + 2000, BASE + 2600, [(BASE + 2010, 1.0)], task="lastless")
    r = _row(w.rows(nc), "lastless")
    assert r["finished"] is False


def test_v7_push_five_minutes_before_lead_start_is_not_pushed(nc, BASE):
    # S-2: pushed = a push logged at or after the first lead attempt's start; a push 5 minutes before it does not count.
    w = World()
    _reviewed_task(w, BASE, "s7", "early-push", verdict="PASS", push_at=-300)
    r = _row(w.rows(nc), "early-push")
    assert r["pushed"] is False


def test_v7_push_at_lead_start_is_pushed(nc, BASE):
    w = World()
    _reviewed_task(w, BASE, "s7b", "on-time", verdict="PASS", push_at=0)
    assert _row(w.rows(nc), "on-time")["pushed"] is True


def test_task_rows_keys(nc, BASE):
    w = World(); t = add_v3(w, BASE)
    assert set(_row(w.rows(nc), t)) >= {"lane", "task", "win", "norm", "total", "finished", "pushed", "attempts",
                                        "reviews", "reviewed", "verdict", "rework", "ftr"}


# ---------- window_lines (V8)

def _v8_lines(nc, B):
    w = World()
    add_v1(w, B); add_v2(w, B); add_v3(w, B); add_v4(w, B)
    return nc.window_lines(w.rows(nc))


def _block(lines, name):
    i = next(i for i, l in enumerate(lines) if l.startswith(f"\n{name}:"))
    return lines[i:i + 3]


def test_v8_window_c_line1(nc, BASE):
    # R = V3 + V4. norm 4.00 + 4.00, total 4.75 + 9.25: redo share 1 - 8/14 = 43%; actual mean 7.00, x1.75;
    # reviews (1 + 2) / 2 = 1.5.
    l1 = _block(_v8_lines(nc, BASE), C_NAME)[0]
    # first-time-right over R (2 reviewed) only.
    assert l1 == (f"\n{C_NAME}: pushed and reviewed 2 | redo share of $ 43% | "
                  "first-time-right 1 of 2 reviewed (50%) | "
                  "clean-pass median $/task 4.00 | normalized $/feature mean 4.00 | actual $/feature mean 7.00 (x1.75) | "
                  "attempts/task 1.00 | reviews/task 1.5")


def test_v8_window_c_lines2_and_3(nc, BASE):
    _, l2, l3 = _block(_v8_lines(nc, BASE), C_NAME)
    assert l2 == "   pushed, never reviewed 1 ($3.00)"
    assert l3 == "   unpushed (finished) 1 ($1.50); unfinished, not pushed 0 ($0.00)"


def test_v8_empty_window_still_prints_lines2_and_3(nc, BASE):
    assert _block(_v8_lines(nc, BASE), A_NAME) == [
        f"\n{A_NAME}: no pushed and reviewed tasks",
        "   pushed, never reviewed 0 ($0.00)",
        "   unpushed (finished) 0 ($0.00); unfinished, not pushed 0 ($0.00)",
    ]


def test_v8_unfinished_unpushed_counted(nc, BASE):
    w = World()
    _run(w.runs, "s8", "lead", "request-lead", BASE, BASE + 600, [(BASE + 10, 2.5)], task="stalled")
    _, _, l3 = _block(nc.window_lines(w.rows(nc)), C_NAME)
    assert l3 == "   unpushed (finished) 0 ($0.00); unfinished, not pushed 1 ($2.50)"


# ---------- read_verdict / first_verdict (V9)

@pytest.mark.parametrize("text,verdict", [
    ("VERDICT: PASS WITH FINDINGS", "PASS WITH FINDINGS"),
    ("no FAIL findings. VERDICT: PASS", "PASS"),
    ("RESCOPE_REQUIRED", "RESCOPE"),
    ("FAIL: x", "FAIL"),
    ("nothing", None),
    ("", None),
    (None, None),
], ids=["pwf", "verdict-beats-earlier-fail", "rescope", "bare-fail", "nothing", "empty", "none"])
def test_v9_read_verdict(nc, text, verdict):
    assert nc.read_verdict(text) == verdict


def _line(ts, content, stop_reason=None):
    m = {"role": "assistant", "content": content}
    if stop_reason: m["stop_reason"] = stop_reason
    return json.dumps({"type": "assistant", "timestamp": ts, "message": m})


def test_v9_first_verdict_reads_first_report(nc, tmp_path):
    f = tmp_path / "agent-rev.jsonl"
    f.write_text("\n".join([
        json.dumps({"type": "user", "timestamp": "2026-10-29T00:59:00Z", "message": {"role": "user", "content": "review"}}),
        _line("2026-10-29T01:00:00Z", [{"type": "text", "text": "VERDICT: FAIL"}], "end_turn"),
        json.dumps({"type": "user", "timestamp": "2026-10-29T01:05:00Z", "message": {"role": "user", "content": "again"}}),
        _line("2026-10-29T01:10:00Z", [{"type": "tool_use", "name": "SubagentHandback",
                                        "input": {"report": "VERDICT: PASS"}}], "tool_use"),
    ]) + "\n")
    assert nc.first_verdict(str(f)) == ("FAIL", nc.ts("2026-10-29T01:00:00Z"), 2)


def test_v9_first_verdict_no_report(nc, tmp_path):
    f = tmp_path / "agent-quiet.jsonl"
    f.write_text(_line("2026-10-29T01:00:00Z", [{"type": "text", "text": "thinking"}], "tool_use") + "\n")
    assert nc.first_verdict(str(f)) == (None, None, 0)


def test_v9_first_verdict_missing_file(nc, tmp_path):
    assert nc.first_verdict(str(tmp_path / "absent.jsonl")) == (None, None, 0)


# ---------- d_end and the D label (V10)

def test_v10_d_end_from_env(nc):
    assert nc.d_end({"NORMCOST2_D_END": "2026-10-29T23:10"}) == nc.T("2026-10-29T23:10")


@integration
def test_v10_d_end_defaults_to_now(nc):
    assert abs(nc.d_end({}) - time.time()) < 5


def test_v10_d_label_and_end_with_env(monkeypatch):
    monkeypatch.setenv("NORMCOST2_D_END", "2026-10-29T23:10")
    m = _load("normcost2_pushed_d_set", NORMCOST2)
    name, _, end = m.W[3]
    assert name == "D first-time-right changes (07:55-23:10)"
    assert end == m.T("2026-10-29T23:10")


def test_v10_d_label_without_env(monkeypatch):
    monkeypatch.delenv("NORMCOST2_D_END", raising=False)
    m = _load("normcost2_pushed_d_unset", NORMCOST2)
    assert m.W[3][0] == "D first-time-right changes (07:55-)"


# ---------- main() end to end (V11)

def _utc(epoch):
    # Transcript timestamps are UTC with a Z; the windows are local time (T), so convert from the local epoch.
    return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _agent(sess_dir, aid, at, parent, prompt, lines):
    """One transcript agent-<aid>.jsonl and its .meta.json in sess_dir/subagents. lines: (epoch, kind, payload);
    every line is an assistant call with a usage block on claude-opus-5-5 (payload = its input tokens for "call");
    kind "report" makes it an end_turn text report holding payload."""
    sub = sess_dir / "subagents"
    sub.mkdir(parents=True, exist_ok=True)
    meta = {"agentType": at, "description": prompt[:40]}
    if parent:
        meta["parentAgentId"] = parent
    (sub / f"agent-{aid}.meta.json").write_text(json.dumps(meta))
    out = [json.dumps({"type": "user", "timestamp": _utc(lines[0][0] - 1),
                       "message": {"role": "user", "content": prompt}})]
    for i, (t, kind, payload) in enumerate(lines):
        msg = {"role": "assistant", "id": f"msg-{aid}-{i}", "model": "claude-opus-5-5",
               "usage": {"input_tokens": payload if kind == "call" else 10, "output_tokens": 10}}
        if kind == "report":
            msg["content"] = [{"type": "text", "text": payload}]
            msg["stop_reason"] = "end_turn"
        else:
            msg["content"] = [{"type": "text", "text": "working"}]
            msg["stop_reason"] = "tool_use"
        out.append(json.dumps({"type": "assistant", "timestamp": _utc(t), "message": msg}))
    (sub / f"agent-{aid}.jsonl").write_text("\n".join(out) + "\n")


def test_v11_main_writes_pushed_unreviewed_and_ftr_share(tmp_path, monkeypatch):
    # Drives the shipped entry point on synthetic files: one pushed task with no change-reviewer, and one pushed
    # task whose first change-reviewer reports VERDICT: PASS with no rework. Both in window C. HOME points at
    # tmp_path so main's expanduser("~/devlop/team-moot/team/general.log") reads the log written here.
    monkeypatch.setenv("HOME", str(tmp_path))
    m = _load("normcost2_pushed_main", NORMCOST2)
    monkeypatch.setattr(m, "P", str(tmp_path / "projects"))
    monkeypatch.setattr(m, "HERE", str(tmp_path))
    B = m.T("2026-10-29T01:00")
    lane_dir = tmp_path / "projects" / "-Users-bob-devlop-team-moot-workcrews-ln-x"
    s1 = lane_dir / "sess1"
    _agent(s1, "lead", "request-lead", None, "Request name: unrev-feat",
           [(B + 10, "call", 1000), (B + 300, "report", "STATUS: complete")])
    _agent(s1, "cod", "port-coder-1", "lead", "code unit 1", [(B + 100, "call", 2000), (B + 150, "report", "done")])
    s2 = lane_dir / "sess2"
    _agent(s2, "lead", "request-lead", None, "Request name: clean-feat",
           [(B + 10, "call", 1000), (B + 400, "report", "STATUS: complete")])
    _agent(s2, "cod", "port-coder-1", "lead", "code unit 1", [(B + 100, "call", 2000), (B + 150, "report", "done")])
    _agent(s2, "rev", "change-reviewer", "lead", "review clean-feat",
           [(B + 200, "call", 1000), (B + 290, "report", "VERDICT: PASS")])
    log = tmp_path / "devlop" / "team-moot" / "team"
    log.mkdir(parents=True)
    (log / "general.log").write_text(
        "2026-10-29 02:00 | Coord-ln | PUSHED ln: pushed feature unrev-feat to exchange\n"
        "2026-10-29 02:05 | Coord-ln | PUSHED ln: pushed feature clean-feat to exchange\n")
    m.main()
    out = (tmp_path / "normcost2.out").read_text()
    assert "pushed, never reviewed 1" in out
    assert "first-time-right 1 of 1 reviewed (100%) | " in out
