#!/usr/bin/env python3
"""spend.py: where the tokens go, by role, by activity, by task.

Reads every Claude Code transcript (main sessions and subagents) under ~/.claude/projects
changed since 2026-10-18 16:57 local. Read-only. Each API call (assistant message id, deduped)
has its prompt prefix priced for the carry split at the prices.py rates (per 1M: in, 5m write,
1h write, cache read, out), through prices.price_key and prices.price, the same lookup agg.py uses.

Per call scan() records: model, its family, effort (from the transcript line when present),
the five token counts, what the call DID (tool categories of its tool_use blocks), what WOKE
it (the user line before it), its assistant text and thinking character counts, and the carry
cost of everything already in context: the share of this call's cached-prefix cost owed to the
floor ("floor/system", the prompt size of the file's first priced call with a nonzero prompt)
and to each live category (earlier tool results by tool category, inbound messages, assistant
tool inputs, assistant text, and a compaction summary). Thinking is counted per call but is not
a carry category. It does not record team, session, role or agent; agg.py attributes each file
to team, session and role. A call whose model has no price key, or whose prompt is zero, gets no
carry and does not set the floor.

Writes calls.pkl (raw) beside this script; agg.py aggregates it into spend.json.
"""
import json, glob, os, re, sys, collections, pickle, time
from datetime import datetime
from multiprocessing import Pool

P = os.path.expanduser("~/.claude/projects")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # prices.py sits beside this file; -I and spec_from_file_location leave HERE off sys.path
from prices import fam, price_key, price
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
START = T("2026-10-18T16:57")

# ---------- classification of what a call does
def bash_cat(cmd):
    c = cmd.strip()
    # drop leading setup commands (cd, export, set, source, ., mkdir, true) and VAR=value assignments
    parts = re.split(r"\s*(?:&&|;|\n)\s*", c)
    parts = [p for p in parts if p and not re.match(r"^(cd|export|set|source|\.|mkdir|true)\b|^[A-Z_][A-Z0-9_]*=\S*$", p)]
    first = parts[0] if parts else c
    first = re.sub(r"^([A-Z_][A-Z0-9_]*=\S*\s+)+", "", first)
    first = re.sub(r"^(timeout\s+\d+\s+|time\s+|nohup\s+|env\s+)", "", first)
    low = c.lower()
    if re.search(r"\bsleep\s+\d|\bwait\b|until\s|while\s.*sleep|tail\s+-f", low) and not re.search(r"\b(test|build)\b", low[:40]):
        return "bash:wait/poll"
    if re.search(r"codeteam\s+watch|codeteam\s+(inbox|tick|status|patrol|registry|sweep|wake|sleep)", low): return "bash:codeteam-loop"
    if re.search(r"\bcodeteam\b", first): return "bash:codeteam-other"
    if re.search(r"(zone-)?test(-one|-changed)?\b|swift test|cargo (nextest|test)|pytest|xcodebuild[^|]*test|moot-test|ctest|make\s+\S*test", low): return "bash:test"
    if re.search(r"swift build|cargo (build|check|clippy)|xcodebuild|make\b|ninja|cmake|sccache", low): return "bash:build"
    w = first.split()[0] if first.split() else ""
    w = os.path.basename(w)
    if w == "git":
        sub = (first.split() + ["", ""])[1]
        if sub in ("commit", "merge", "rebase", "cherry-pick", "push", "reset", "checkout", "switch", "worktree", "add", "stash", "branch", "tag", "fetch", "pull"): return "bash:git-write"
        return "bash:git-read"
    if w in ("gh",): return "bash:gh"
    if w in ("rg", "grep", "find", "ls", "cat", "head", "tail", "sed", "awk", "wc", "fd", "tree", "jq", "diff", "stat", "du", "file", "sort", "uniq", "cut", "xargs", "echo", "printf", "test", "["): return "bash:read/search"
    if w in ("python3", "python", "node", "ruby", "perl", "swift", "bash", "sh", "zsh"): return "bash:script"
    return "bash:other"

def tool_cat(name, inp):
    if name == "Bash": return bash_cat(str((inp or {}).get("command", "")))
    if name in ("Read", "NotebookRead"): return "read"
    if name in ("Edit", "MultiEdit", "Write", "NotebookEdit"): return "edit"
    if name in ("Grep", "Glob", "LS"): return "search"
    if name in ("Agent", "Task"): return "spawn"
    if name in ("TaskOutput", "BashOutput", "AgentOutput", "KillShell", "KillBash", "TaskStop"): return "bg-output"
    if name in ("TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet"): return "todo"
    if name in ("ScheduleWakeup", "Sleep", "Monitor", "Wait"): return "wait/poll"
    if name in ("SendMessage", "SendUserMessage"): return "message"
    if name in ("WebFetch", "WebSearch"): return "web"
    if name == "Skill" or name == "SlashCommand": return "skill"
    if name.startswith("mcp__"):
        srv = name.split("__")[1] if len(name.split("__")) > 1 else "mcp"
        return "mcp:" + srv
    return "tool:" + name

# ---------- per-file scan
def scan(f):
    rec = dict(file=f, calls=[], compactions=[], first_prompt=None, last_text="", commits=0, spawns=0,
               t0=None, t1=None, errors=0)
    tool_of = {}         # tool_use_id -> category
    live = collections.Counter()  # category -> tokens in context (estimate)
    pending_trigger = "start"; turn = 0; started = False
    floor = None
    try:
        fh = open(f, errors="ignore")
    except OSError:
        return rec
    msgs = collections.OrderedDict()  # msg id -> call dict (merged over its lines)
    order = []
    for line in fh:
        if line.startswith('{"type":"api-request') or line.startswith('{"type":"queue-operation') or '"type":"api-request-blob"' in line[:80]:
            continue
        try: d = json.loads(line)
        except ValueError: rec["errors"] += 1; continue
        ty = d.get("type")
        ts = d.get("timestamp")
        t = None
        if ts:
            try: t = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            except ValueError: t = None
        if ty == "system" and d.get("subtype") == "compact_boundary":
            cm = d.get("compactMetadata") or {}
            rec["compactions"].append((t, cm.get("preTokens", 0), cm.get("postTokens", 0), cm.get("trigger")))
            live.clear(); live["compact-summary"] = cm.get("postTokens", 0) or 0
            pending_trigger = "post-compact"
            continue
        if ty == "user":
            m = d.get("message") or {}
            c = m.get("content")
            if isinstance(c, str):
                s = c.lstrip()
                if rec["first_prompt"] is None: rec["first_prompt"] = s[:1500]
                if s.startswith("<task-notification>"): trig = "task-notification"
                elif s.startswith("This session is being continued"): trig = "post-compact"
                elif s.startswith("<local-command") or s.startswith("<command-"): trig = "command"
                elif not started: trig = "start"
                else: trig = "message"
                if trig != "post-compact" or pending_trigger != "post-compact": pending_trigger = trig
                if trig != "start": live["inbound-msg"] += len(s) // 4
                turn += 1
            elif isinstance(c, list):
                hasres = False; texts = 0
                for b in c:
                    if not isinstance(b, dict): continue
                    if b.get("type") == "tool_result":
                        hasres = True
                        cat = tool_of.get(b.get("tool_use_id"), "tool:?")
                        bc = b.get("content")
                        n = len(bc) if isinstance(bc, str) else len(json.dumps(bc)) if bc else 0
                        live["result:" + cat] += n // 4
                        rec.setdefault("res", collections.Counter())
                        rec["res"]["n:" + cat] += 1; rec["res"]["tok:" + cat] += n // 4
                    elif b.get("type") == "text":
                        tx = b.get("text", "")
                        texts += len(tx)
                        if rec["first_prompt"] is None: rec["first_prompt"] = tx[:1500]
                        if tx.lstrip().startswith("<task-notification>"):
                            pending_trigger = "task-notification"
                if hasres:
                    pending_trigger = "tool-result"
                else:
                    if pending_trigger not in ("task-notification",):
                        pending_trigger = "start" if not started else "message"
                    turn += 1
                    live["inbound-msg"] += texts // 4
            continue
        if ty == "attachment":
            continue
        if ty != "assistant": continue
        m = d.get("message") or {}
        mid = m.get("id") or d.get("uuid")
        fm = fam(m.get("model"))
        if t:
            rec["t0"] = rec["t0"] or t; rec["t1"] = t
        cr = msgs.get(mid)
        if cr is None:
            u = m.get("usage") or {}
            cc = u.get("cache_creation") or {}
            w1 = cc.get("ephemeral_1h_input_tokens", 0) or 0
            w5 = (cc.get("ephemeral_5m_input_tokens", 0) or 0) if cc else (u.get("cache_creation_input_tokens", 0) or 0)
            rd = u.get("cache_read_input_tokens", 0) or 0; inp = u.get("input_tokens", 0) or 0; out = u.get("output_tokens", 0) or 0
            eff = d.get("effort") or (d.get("perTurnEffort") if isinstance(d.get("perTurnEffort"), str) else None)
            cr = dict(id=mid, t=t, fam=fm, model=m.get("model"), eff=eff, inp=inp, w5=w5, w1=w1, rd=rd, out=out,
                      acts=[], trig=pending_trigger, turn=turn, carry=None, text=0, think=0)
            msgs[mid] = cr; order.append(mid)
            started = True
            # carry: split this call's cached-prefix cost over what is live in context
            prompt = inp + w5 + w1 + rd
            pk = price_key(fm, m.get("model"))
            if pk and prompt:
                pi, p5, p1, pr, po = price(pk, prompt)
                pre_cost = (w5 * p5 + w1 * p1 + rd * pr + inp * pi) / 1e6
                if floor is None:
                    floor = prompt; cr["floor"] = prompt
                tot_live = sum(live.values())
                base = max(floor, 0)
                # floor (system prompt + tools + CLAUDE.md + first prompt) is the part of prompt not explained by live items
                explained = min(tot_live, max(prompt - min(base, prompt), 0))
                carry = {}
                fl = max(prompt - explained, 0)
                carry["floor/system"] = pre_cost * fl / prompt
                if tot_live and explained:
                    for k, v in live.items():
                        carry[k] = pre_cost * (explained * v / tot_live) / prompt
                cr["carry"] = carry
            pending_trigger = "self"  # if no user line intervenes, same message continues
        # content blocks
        for b in m.get("content") or []:
            if not isinstance(b, dict): continue
            bt = b.get("type")
            if bt == "tool_use":
                cat = tool_cat(b.get("name", ""), b.get("input"))
                tool_of[b.get("id")] = cat
                cr["acts"].append(cat)
                live["assistant-tool-input"] += len(json.dumps(b.get("input") or {})) // 4
                if cat == "spawn": rec["spawns"] += 1
                if cat == "bash:git-write" and "commit" in str((b.get("input") or {}).get("command", "")): rec["commits"] += 1
            elif bt == "text":
                tx = b.get("text", "")
                cr["text"] += len(tx)
                if tx.strip(): rec["last_text"] = tx[-1500:]
                live["assistant-text"] += len(tx) // 4
            elif bt == "thinking":
                cr["think"] += len(b.get("thinking", "") or "")
        u = m.get("usage") or {}
        if (u.get("output_tokens") or 0) > cr["out"]: cr["out"] = u.get("output_tokens")
    rec["calls"] = [msgs[k] for k in order]
    rec["floor"] = floor or 0
    return rec

def main():
    t_start = time.time()
    files = []
    for f in glob.glob(f"{P}/*/*.jsonl") + glob.glob(f"{P}/*/*/subagents/**/*.jsonl", recursive=True):
        try:
            if os.path.getmtime(f) >= START: files.append(f)
        except OSError: pass
    files.sort(key=lambda f: -os.path.getsize(f))
    print(len(files), "files", flush=True)
    out = []
    with Pool(6) as pool:
        for i, r in enumerate(pool.imap_unordered(scan, files, chunksize=4)):
            # a file changed after START can still hold earlier calls
            r["calls"] = [c for c in r["calls"] if c["t"] and c["t"] >= START]
            if r["calls"] or r["compactions"]: out.append(r)
            if i % 2000 == 0: print(i, round(time.time() - t_start), flush=True)
    pickle.dump(out, open(os.path.join(HERE, "calls.pkl"), "wb"))
    print("done", len(out), "files with calls", round(time.time() - t_start), "s", flush=True)

if __name__ == "__main__":
    main()
