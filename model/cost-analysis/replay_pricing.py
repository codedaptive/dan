"""replay_pricing.py: price every finished replay run under a results folder from its own token counts, per model,
and report call counts, turns, model time and tool time beside the cost.

Run (from the repo root):
  python3 model/cost-analysis/replay_pricing.py [--results DIR] [--out PREFIX]
DIR defaults to /private/tmp/rr-results; PREFIX defaults to model/cost-analysis/replay-pricing. The script writes
PREFIX.json and PREFIX.csv. Every file under DIR is opened with mode "r" only: the results folder is live and is
never written. The guard asks the kernel rather than reading path text, because path text and the kernel
disagree: "DIR/" + ".json" is DIR/.json, a symlink followed by ".." resolves somewhere a lexical abspath does not,
and a case alias (/private/tmp/RR-RESULTS on APFS) names the same folder as DIR.
  - The destinations PREFIX.json and PREFIX.csv are built first. Each one's directory is opened as a directory
    fd; the kernel resolves symlinks, ".." and case there.
  - From each fd the guard walks up by opening ".." relative to it, to the root (the directory whose ".." is
    itself), comparing every (st_dev, st_ino) with DIR's. A match means the output would land in DIR or under it.
    A destination whose file name is empty or starts with "." (PREFIX ending in "/" or "/.") is refused too.
    On refusal the script prints a message to stderr, exits 2 and writes nothing.
  - The writes go through the same fds: a temp file is created in the fd's directory with O_CREAT | O_EXCL and
    renamed onto the destination name within that directory. The folder checked is the folder written, with no
    gap for a swap between check and write, and an existing PREFIX.json or PREFIX.csv that is a hardlink or
    symlink to an input file is replaced as a directory entry, never written through.

Input: each subdirectory of DIR is one run, taken in name order.
  result.json   status, returncode, case, effort_label (written by the replay harness when the run ends).
  command.json  argv of the run's claude invocation.
  stream.jsonl  Claude Code's stream-json output: a system/init event (model, no timestamp), assistant and user
                events (with timestamps), and a final result event (modelUsage, num_turns, duration_ms,
                duration_api_ms; no timestamp).
A subdirectory without result.json is still running: it is listed in "running" and none of its files is read (its
stream.jsonl may hold a half-written line). A finished run whose result event has an empty or missing modelUsage,
or whose stream has no result event at all, is listed in "nothing_to_price"; in practice these runs hold a single
"<synthetic>" assistant event.

Why cost comes from modelUsage and not from the stream: the usage on
each assistant stream event is a snapshot taken when the message starts. It is identical on every repeat of a
message.id, its output count is about 5% of the true one, and non-Claude models fold cache reads into input. The
result event's modelUsage holds the run's real per-model totals, so tokens are priced from it. The stream supplies
what modelUsage lacks: call counts, each call's prompt size (for the long-context tiers), the 5m/1h cache-write
split, timestamps and tool time. costUSD and total_cost_usd are never read: the cost is ours, from prices.py.

Definitions, per run (run_record):
  run, case, effort_label, status, returncode  folder name; the rest from result.json.
  command        the exact replay_pricing.py invocation that produced the figures, shlex.join(sys.orig_argv):
                 the interpreter, its flags, the script path and every argument, as the process was started. It is
                 the same string as the report's top-level "command". Called as a library (main(argv) with an
                 explicit list, or scan / run_record directly with no command) there is no command line to record,
                 so the string is rebuilt as "python3 model/cost-analysis/replay_pricing.py" plus the arguments.
  run_argv       the run's own claude argv from command.json, shell-quoted (shlex.join); JSON only; null when
                 command.json or its argv is absent.
  init_model     the system/init event's "model".
  models         keyed by the modelUsage key, e.g. "gpt-6.1-sol(xhigh)[1m]". Each entry:
    norm_model   prices.norm_model(key), the name stream messages carry ("gpt-6.1-sol").
    price_key    prices.price_key(prices.fam(key), key); None means unpriced.
    tokens       {input, cache_read, cache_write_5m, cache_write_1h, output} from modelUsage inputTokens,
                 cacheReadInputTokens, cacheCreationInputTokens (split below) and outputTokens. thinkingTokens is
                 not added: it is already counted inside outputTokens.
    calls        distinct stream message.ids whose prices.norm_model(message.model, or init_model when the message
                 has no model) equals norm_model.
    long_calls   of those calls, the ones whose prompt is above the model's long-context threshold: prices.SOL_BIG
                 for key "sol", prices.HAIKU_BIG for key "haiku"; 0 for every other key. A call's prompt is
                 input + cache read + cache creation from its stream usage (first occurrence of its message.id).
    tier_share   {"input": s_in, "output": s_out}. s_in = long calls' stream prompt tokens / all this model's
                 stream prompt tokens; s_out = long_calls / calls; each 0 when its denominator is 0.
    cost_usd     null when price_key is None, else, with base = prices.PRICE[key] and
                 long = prices.price(key, threshold + 1) (base when the key has no threshold):
                   rate(slot) = (1 - s) * base[slot] + s * long[slot],
                   s = s_in for input, both cache writes and cache read; s = s_out for output;
                   cost = (input*rate_in + w5*rate_5m + w1*rate_1h + read*rate_read + output*rate_out) / 1e6.
                 The tier is a share, not a per-call price, because modelUsage gives only totals per model.
    priced       true when price_key is not None. An unpriced model is never given a cost of 0.
    stream_sums  {input, cache_read, cache_write, output}: this model's stream usage summed over its calls,
                 de-duplicated by message.id with the first occurrence kept.
    shortfall    modelUsage minus stream_sums for input, cache_read, cache_write (w5 + w1) and output. It shows how
                 far the start-of-message snapshots fall short of the true counts.
  Cache-write split: cacheCreationInputTokens is split by this model's stream 1h share,
    w1 = round(total * stream_1h / (stream_5m + stream_1h)) (Python round: halves go to the even number) and
    w5 = total - w1, from the stream usage's
    cache_creation.ephemeral_5m_input_tokens / ephemeral_1h_input_tokens. With no breakdown (missing, or both 0)
    everything is w5. A call with no cache_creation object counts its cache_creation_input_tokens as 5m.
  cost_usd         the sum of the priced models' cost_usd.
  unpriced_models  the modelUsage keys whose price_key is None.
  cost_complete    true when unpriced_models is empty; when false, cost_usd is a lower bound.
  turns            {"num_turns": result event num_turns, "assistant_calls": distinct message.ids, all models}.
  model_time_s     result event duration_api_ms / 1000. This is Claude Code's own total of time spent waiting on
                   the model API, main loop plus subagents, so it is wall time summed over requests (it can exceed
                   duration_s when subagents run in parallel). The stream has no per-request end time, so a total
                   from timestamps would only bound it; duration_api_ms is the measured figure. Null when the
                   result event lacks duration_api_ms.
  tool_time_s      each tool call runs from the timestamp of the assistant event holding its tool_use block to the
                   timestamp of the user event holding the tool_result with the same tool_use_id (first occurrence
                   of each). tool_time_s is the length of the union of those intervals; tool_time_sum_s is their
                   plain sum (larger when tools run in parallel, e.g. subagents). Both are WALL time: the stream
                   records only timestamps, no CPU time, so nothing finer can be derived from it. A subagent's
                   interval (Agent tool) covers the model time spent inside it as well. Events without a
                   timestamp are skipped; an interval whose tool_result is stamped before its tool_use counts as 0.
  tool_calls       matched tool_use/tool_result pairs; tool_calls_unmatched counts tool_uses with no tool_result.
  duration_s       result event duration_ms / 1000; null when the result event lacks duration_ms.
  time_range       {start, end}: the first and last "timestamp" in stream order, ISO8601 text as written. The init
                   and result events carry none.
  stream_bad_lines lines of stream.jsonl that are not JSON (skipped).
  sources          for each priced, counted or timed figure above, the field or rule that produced it. It does not
                   cover run, unpriced_models, cost_complete, tool_calls, tool_calls_unmatched or
                   stream_bad_lines.

JSON (PREFIX.json): the scan() dict, indent=1:
  {"command": the replay_pricing invocation, "results_dir": DIR, "definitions": {name: rule},
   "runs": [run_record...], "running": [names], "nothing_to_price": [names],
   "unreadable": [{"run": name, "error": "ExceptionType: message"}...]}
  unreadable lists finished runs whose files could not be read or priced (a stream line that is JSON but not an
  event object, a timestamp that does not parse, a result.json that is not JSON, ...). Each is recorded with the
  error and the scan goes on to the next run, so one malformed run does not abort the report.

CSV (PREFIX.csv): one row per (run, model), then one row per run with model "TOTAL". Columns:
  run, case, effort_label, model, price_key, calls, long_calls, tier_share_input, tier_share_output, input,
  cache_read, cache_write_5m, cache_write_1h, output, cost_usd, num_turns, assistant_calls, model_time_s,
  tool_time_s, duration_s, start, end, command
  Model rows: model is the modelUsage key; cost_usd is empty when the model is unpriced. Run-level columns
  (num_turns .. command) repeat on every row of the run; command is the replay_pricing invocation defined above,
  as in the JSON (the run's own argv, run_argv, is in the JSON only). TOTAL rows: price_key, tier_share_* empty;
  calls is assistant_calls; long_calls and the token columns are sums over the run's models; cost_usd is the run's
  cost_usd (the priced models only: see cost_complete in the JSON). Running, nothing-to-price and unreadable runs
  are listed in the JSON only."""
import argparse, csv, datetime, json, os, secrets, shlex, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # prices.py sits beside this file; -I leaves HERE off sys.path
import prices  # used as prices.X throughout so tests can monkeypatch prices.SOL_BIG / prices.HAIKU_BIG

DEFAULT_RESULTS = "/private/tmp/rr-results"
DEFAULT_PREFIX = os.path.join(HERE, "replay-pricing")
CSV_COLUMNS = ["run", "case", "effort_label", "model", "price_key", "calls", "long_calls", "tier_share_input",
               "tier_share_output", "input", "cache_read", "cache_write_5m", "cache_write_1h", "output", "cost_usd",
               "num_turns", "assistant_calls", "model_time_s", "tool_time_s", "duration_s", "start", "end",
               "command"]
# PRICE tuple slots (prices.py): input, 5m cache write, 1h cache write, cache read, output.
IN, W5, W1, READ, OUT = range(5)

DEFINITIONS = {
    "tokens": "result.modelUsage[key]: inputTokens, cacheReadInputTokens, cacheCreationInputTokens (5m/1h split by "
              "the stream's cache_creation 1h share), outputTokens; thinkingTokens is inside outputTokens",
    "calls": "distinct stream message.ids whose norm_model(message.model or init model) equals the key's norm_model",
    "long_calls": "calls whose stream prompt (input + cache read + cache creation) is above prices.SOL_BIG (sol) or "
                  "prices.HAIKU_BIG (haiku); 0 for other keys",
    "tier_share": "input: long calls' stream prompt tokens / all stream prompt tokens; output: long_calls / calls",
    "cost_usd": "result.modelUsage tokens priced with prices.PRICE / prices.price; tiers by stream prompt share; "
                "null when the model has no price key; run cost_usd sums the priced models",
    "stream_sums": "stream usage per model, de-duplicated by message.id (first occurrence kept)",
    "shortfall": "modelUsage minus stream_sums (cache_write: w5 + w1 against the stream's cache creation)",
    "turns": "num_turns: result.num_turns; assistant_calls: distinct stream message.ids",
    "model_time_s": "result.duration_api_ms / 1000: Claude Code's total API wait, main loop plus subagents",
    "tool_time_s": "wall-time union of [tool_use event timestamp, matching tool_result event timestamp]; the stream "
                   "holds no CPU time",
    "tool_time_sum_s": "plain sum of the same intervals",
    "duration_s": "result.duration_ms / 1000",
    "time_range": "first and last stream timestamp, in stream order",
}


def _ts(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _read_json(path):
    with open(path, "r") as f:
        return json.load(f)


def _read_stream(path):
    """(events, bad_line_count) of a finished run's stream.jsonl."""
    events, bad = [], 0
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except ValueError:
                bad += 1
    return events, bad


def _result_event(events):
    return next((e for e in reversed(events) if e.get("type") == "result"), {})


def _threshold(key):
    """Long-context threshold for a price key, read from prices at call time (so a monkeypatch applies)."""
    if key == "sol":
        return prices.SOL_BIG
    if key == "haiku":
        return prices.HAIKU_BIG
    return None


def _calls(events, init_model):
    """message.id -> {"norm", "input", "cache_read", "w5", "w1", "write", "output", "prompt"} from the first
    assistant event carrying that id (later repeats hold the same start-of-message snapshot)."""
    calls = {}
    for e in events:
        if e.get("type") != "assistant":
            continue
        msg = e.get("message") or {}
        mid = msg.get("id")
        if mid is None or mid in calls:
            continue
        u = msg.get("usage") or {}
        inp = u.get("input_tokens") or 0
        read = u.get("cache_read_input_tokens") or 0
        cc = u.get("cache_creation")
        if isinstance(cc, dict):
            w5 = cc.get("ephemeral_5m_input_tokens") or 0
            w1 = cc.get("ephemeral_1h_input_tokens") or 0
            write = u.get("cache_creation_input_tokens")
            write = (w5 + w1) if write is None else write
        else:
            # No breakdown: the flat creation count is taken as 5m writes, because 5m is the default cache
            # lifetime; 1h writes are known only from the breakdown.
            write = u.get("cache_creation_input_tokens") or 0
            w5, w1 = write, 0
        calls[mid] = {"norm": prices.norm_model(msg.get("model") or init_model), "input": inp, "cache_read": read,
                      "w5": w5, "w1": w1, "write": write, "output": u.get("output_tokens") or 0,
                      "prompt": inp + read + write}
    return calls


def _model_entry(key, mu, calls):
    norm = prices.norm_model(key)
    pkey = prices.price_key(prices.fam(key), key)
    mine = [c for c in calls.values() if c["norm"] == norm]
    thr = _threshold(pkey)
    long_ = [c for c in mine if thr is not None and c["prompt"] > thr]
    prompt_all = sum(c["prompt"] for c in mine)
    s_in = (sum(c["prompt"] for c in long_) / prompt_all) if prompt_all else 0
    s_out = (len(long_) / len(mine)) if mine else 0

    creation = mu.get("cacheCreationInputTokens") or 0
    s5, s1 = sum(c["w5"] for c in mine), sum(c["w1"] for c in mine)
    w1 = round(creation * s1 / (s5 + s1)) if (s5 + s1) else 0
    tokens = {"input": mu.get("inputTokens") or 0, "cache_read": mu.get("cacheReadInputTokens") or 0,
              "cache_write_5m": creation - w1, "cache_write_1h": w1, "output": mu.get("outputTokens") or 0}

    cost = None
    if pkey is not None:
        base = prices.PRICE[pkey]
        long_rates = prices.price(pkey, thr + 1) if thr is not None else base
        rate = lambda slot, s: (1 - s) * base[slot] + s * long_rates[slot]
        cost = (tokens["input"] * rate(IN, s_in) + tokens["cache_write_5m"] * rate(W5, s_in)
                + tokens["cache_write_1h"] * rate(W1, s_in) + tokens["cache_read"] * rate(READ, s_in)
                + tokens["output"] * rate(OUT, s_out)) / 1e6

    sums = {"input": sum(c["input"] for c in mine), "cache_read": sum(c["cache_read"] for c in mine),
            "cache_write": sum(c["write"] for c in mine), "output": sum(c["output"] for c in mine)}
    shortfall = {"input": tokens["input"] - sums["input"], "cache_read": tokens["cache_read"] - sums["cache_read"],
                 "cache_write": creation - sums["cache_write"], "output": tokens["output"] - sums["output"]}
    return {"norm_model": norm, "price_key": pkey, "tokens": tokens, "calls": len(mine), "long_calls": len(long_),
            "tier_share": {"input": s_in, "output": s_out}, "cost_usd": cost, "priced": pkey is not None,
            "stream_sums": sums, "shortfall": shortfall}


def _tool_times(events):
    """(union_s, sum_s, matched, unmatched) over tool_use -> tool_result intervals, wall time."""
    starts, ends = {}, {}
    for e in events:
        t = e.get("timestamp")
        if t is None:
            continue
        content = (e.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for b in content:
            if not isinstance(b, dict):
                continue
            if e.get("type") == "assistant" and b.get("type") == "tool_use" and b.get("id"):
                starts.setdefault(b["id"], _ts(t))
            elif e.get("type") == "user" and b.get("type") == "tool_result" and b.get("tool_use_id"):
                ends.setdefault(b["tool_use_id"], _ts(t))
    spans = sorted((starts[i], max(starts[i], ends[i])) for i in starts if i in ends)
    total = sum(b - a for a, b in spans)
    union, cur_a, cur_b = 0.0, None, None
    for a, b in spans:
        if cur_b is None or a > cur_b:
            if cur_b is not None:
                union += cur_b - cur_a
            cur_a, cur_b = a, b
        else:
            cur_b = max(cur_b, b)
    if cur_b is not None:
        union += cur_b - cur_a
    return union, total, len(spans), sum(1 for i in starts if i not in ends)


def _load(run_dir):
    events, bad = _read_stream(os.path.join(run_dir, "stream.jsonl"))
    return events, bad, _result_event(events)


def _default_command(results_dir):
    """The invocation recorded when there is no command line to record (scan or run_record called directly with
    no command): rebuilt, not exact; see "command" in the module docstring."""
    return shlex.join(["python3", "model/cost-analysis/replay_pricing.py", "--results", results_dir])


def run_record(run_dir, command=None, _loaded=None):
    """Priced record of one finished run (see the module docstring for every field). command is the
    replay_pricing invocation; None gives _default_command of the run's parent folder."""
    events, bad, res = _loaded or _load(run_dir)
    result = _read_json(os.path.join(run_dir, "result.json"))
    cmd_path = os.path.join(run_dir, "command.json")
    argv = _read_json(cmd_path).get("argv") if os.path.exists(cmd_path) else None
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    init_model = init.get("model")
    calls = _calls(events, init_model)

    models = {k: _model_entry(k, mu, calls) for k, mu in (res.get("modelUsage") or {}).items()}
    unpriced = [k for k, m in models.items() if not m["priced"]]
    union, total, matched, unmatched = _tool_times(events)
    stamps = [e["timestamp"] for e in events if e.get("timestamp")]
    ms = lambda f: (res[f] / 1000) if res.get(f) is not None else None
    return {
        "run": os.path.basename(os.path.normpath(run_dir)),
        "case": result.get("case"), "effort_label": result.get("effort_label"),
        "status": result.get("status"), "returncode": result.get("returncode"),
        "command": command or _default_command(os.path.dirname(os.path.normpath(run_dir))),
        "run_argv": shlex.join(argv) if argv else None,
        "init_model": init_model,
        "models": models,
        "cost_usd": sum(m["cost_usd"] for m in models.values() if m["priced"]),
        "unpriced_models": unpriced,
        "cost_complete": not unpriced,
        "turns": {"num_turns": res.get("num_turns"), "assistant_calls": len(calls)},
        "model_time_s": ms("duration_api_ms"),
        "tool_time_s": union, "tool_time_sum_s": total,
        "tool_calls": matched, "tool_calls_unmatched": unmatched,
        "duration_s": ms("duration_ms"),
        "time_range": {"start": stamps[0] if stamps else None, "end": stamps[-1] if stamps else None},
        "stream_bad_lines": bad,
        "sources": {
            "case/effort_label/status/returncode": "result.json",
            "command": "shlex.join(sys.orig_argv) when run from the command line; rebuilt as python3 "
                       "model/cost-analysis/replay_pricing.py plus the arguments when scan()/run_record are called "
                       "as a library",
            "run_argv": "command.json argv, shlex.join",
            "init_model": "stream system/init model",
            "models[*].tokens": DEFINITIONS["tokens"],
            "models[*].calls": DEFINITIONS["calls"],
            "models[*].long_calls": DEFINITIONS["long_calls"],
            "models[*].tier_share": DEFINITIONS["tier_share"],
            "models[*].cost_usd": "result.modelUsage[*] tokens priced with prices.price; tiers by stream prompt share",
            "models[*].stream_sums": DEFINITIONS["stream_sums"],
            "models[*].shortfall": DEFINITIONS["shortfall"],
            "cost_usd": "sum of priced models' cost_usd",
            "turns": DEFINITIONS["turns"],
            "model_time_s": DEFINITIONS["model_time_s"],
            "tool_time_s": DEFINITIONS["tool_time_s"],
            "tool_time_sum_s": DEFINITIONS["tool_time_sum_s"],
            "duration_s": DEFINITIONS["duration_s"],
            "time_range": DEFINITIONS["time_range"],
        },
    }


def scan(results_dir, command=None):
    """Report over every run folder in results_dir: priced runs, running runs, runs with nothing to price, and
    finished runs that could not be read (recorded with the error; the scan continues past them)."""
    rep = {"command": command or _default_command(results_dir),
           "results_dir": results_dir, "definitions": DEFINITIONS,
           "runs": [], "running": [], "nothing_to_price": [], "unreadable": []}
    for name in sorted(os.listdir(results_dir)):
        d = os.path.join(results_dir, name)
        if not os.path.isdir(d):
            continue
        if not os.path.exists(os.path.join(d, "result.json")):
            rep["running"].append(name)  # still being written: none of its files is read
            continue
        # Broad on purpose: any malformed file in one finished run (non-object JSON line, unparseable timestamp,
        # bad result.json) is that run's problem, recorded with its error; the other runs are still priced.
        try:
            loaded = _load(d)
            if not loaded[2].get("modelUsage"):
                rep["nothing_to_price"].append(name)
                continue
            rec = run_record(d, rep["command"], loaded)
        except Exception as e:
            rep["unreadable"].append({"run": name, "error": "%s: %s" % (type(e).__name__, e)})
            continue
        rep["runs"].append(rec)
    return rep


def _csv_rows(rec):
    shared = {"run": rec["run"], "case": rec["case"], "effort_label": rec["effort_label"],
              "num_turns": rec["turns"]["num_turns"], "assistant_calls": rec["turns"]["assistant_calls"],
              "model_time_s": rec["model_time_s"], "tool_time_s": rec["tool_time_s"],
              "duration_s": rec["duration_s"], "start": rec["time_range"]["start"],
              "end": rec["time_range"]["end"], "command": rec["command"]}
    tok_cols = ("input", "cache_read", "cache_write_5m", "cache_write_1h", "output")
    rows = []
    for key, m in rec["models"].items():
        row = dict(shared, model=key, price_key=m["price_key"] or "", calls=m["calls"], long_calls=m["long_calls"],
                   tier_share_input=m["tier_share"]["input"], tier_share_output=m["tier_share"]["output"],
                   cost_usd="" if m["cost_usd"] is None else m["cost_usd"])
        row.update({c: m["tokens"][c] for c in tok_cols})
        rows.append(row)
    total = dict(shared, model="TOTAL", price_key="", calls=rec["turns"]["assistant_calls"],
                 long_calls=sum(m["long_calls"] for m in rec["models"].values()),
                 tier_share_input="", tier_share_output="", cost_usd=rec["cost_usd"])
    total.update({c: sum(m["tokens"][c] for m in rec["models"].values()) for c in tok_cols})
    rows.append(total)
    return rows


_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY


def _destinations(prefix):
    """The two output paths, built once so the guard checks exactly the names that are written."""
    return {"json": prefix + ".json", "csv": prefix + ".csv"}


def _open_dest_dirs(dests):
    """{kind: (dir_fd, basename)} for each destination. The kernel resolves the directory part (symlinks, "..",
    case aliases) when it is opened; every later check and write goes through that fd, never the path text."""
    opened = {}
    try:
        for kind, dest in dests.items():
            opened[kind] = (os.open(os.path.dirname(dest) or ".", _DIR_FLAGS), os.path.basename(dest))
    except BaseException:
        _close_dest_dirs(opened)
        raise
    return opened


def _close_dest_dirs(opened):
    for dfd, _ in opened.values():
        os.close(dfd)


def _refusal(opened, results_dir):
    """Why writing through these directory fds could touch results_dir, or None when it cannot.
    Refuses a destination whose basename is empty or starts with "." (a prefix ending in "/" or "/." names a
    folder, not a file), and any destination whose opened directory, or any ancestor reached by opening ".."
    relative to it, has the same (st_dev, st_ino) as results_dir. The walk stops at the root, the one directory
    whose ".." is itself."""
    rs = os.stat(results_dir)
    target = (rs.st_dev, rs.st_ino)
    for dfd, base in opened.values():
        if not base or base.startswith("."):
            return "output name %r is empty or hidden: the prefix names a folder" % base
        fd = os.dup(dfd)  # walk on a copy so the write fd stays where it was opened
        try:
            while True:
                st = os.fstat(fd)
                here = (st.st_dev, st.st_ino)
                if here == target:
                    return "output folder is the results folder or lies inside it"
                parent = os.open("..", _DIR_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = parent  # from here the finally closes the parent, whatever fstat does
                ps = os.fstat(fd)
                if (ps.st_dev, ps.st_ino) == here:
                    break  # the root: its ".." is itself
        finally:
            os.close(fd)
    return None


def _write_at(dfd, name, write, newline=None):
    """Write through write(f) to a new temp file in the directory dfd, then rename it onto name in the same dfd.
    The rename swaps the directory entry, so a name that is a hardlink or symlink to another file (an input run
    file) is replaced, never written through. The temp file is created 0o666 less the umask."""
    tmp = ".replay-pricing-%d-%s.tmp" % (os.getpid(), secrets.token_hex(4))
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666, dir_fd=dfd)
    try:
        with os.fdopen(fd, "w", newline=newline) as f:
            write(f)
        os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)
    except BaseException:
        try:
            os.unlink(tmp, dir_fd=dfd)
        except FileNotFoundError:
            pass
        raise


def write_outputs(report, prefix, _opened=None):
    """Write PREFIX.json (the report, indent=1) and PREFIX.csv (see the module docstring), each through a temp file
    renamed into place. main() passes the directory fds it checked (_opened) so the folder checked is the folder
    written; called alone, write_outputs opens and closes its own."""
    opened = _opened if _opened is not None else _open_dest_dirs(_destinations(prefix))
    try:
        dfd, name = opened["json"]
        _write_at(dfd, name, lambda f: json.dump(report, f, indent=1))

        def write_csv(f):
            w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            w.writeheader()
            for rec in report["runs"]:
                w.writerows(_csv_rows(rec))
        dfd, name = opened["csv"]
        _write_at(dfd, name, write_csv, newline="")
    finally:
        if _opened is None:
            _close_dest_dirs(opened)


def main(argv=None):
    """CLI entry; argv None means sys.argv[1:]. Returns the exit code. The recorded command is
    shlex.join(sys.orig_argv) when argv is None (the exact process command line), else rebuilt from argv."""
    ap = argparse.ArgumentParser(description="Price replay runs from result.modelUsage tokens.")
    ap.add_argument("--results", default=DEFAULT_RESULTS)
    ap.add_argument("--out", default=DEFAULT_PREFIX, help="output prefix: PREFIX.json and PREFIX.csv")
    args = ap.parse_args(argv)
    try:
        opened = _open_dest_dirs(_destinations(args.out))
    except OSError as e:
        print("replay_pricing: cannot open the output folder of %s: %s" % (args.out, e), file=sys.stderr)
        return 2
    # The fds stay open from the check through the write, so a rename or symlink swap in between cannot redirect
    # the write into a folder that was not checked.
    try:
        try:
            why = _refusal(opened, args.results)
        except OSError as e:
            why = "cannot check against the results folder: %s" % e
        if why:
            print("replay_pricing: refusing to write %s (results folder %s): %s" % (args.out, args.results, why),
                  file=sys.stderr)
            return 2
        if argv is None:
            cmd = shlex.join(sys.orig_argv)
        else:
            cmd = shlex.join(["python3", "model/cost-analysis/replay_pricing.py"] + list(argv))
        rep = scan(args.results, command=cmd)
        write_outputs(rep, args.out, opened)
    finally:
        _close_dest_dirs(opened)
    print("replay_pricing: %d priced, %d running, %d nothing to price, %d unreadable -> %s.json, %s.csv"
          % (len(rep["runs"]), len(rep["running"]), len(rep["nothing_to_price"]), len(rep["unreadable"]),
             args.out, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
