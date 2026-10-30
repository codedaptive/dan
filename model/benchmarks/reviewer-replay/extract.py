#!/opt/homebrew/bin/python3
"""Case extractor for the change-reviewer replay harness (DESIGN.md, SPEC-role-tuning.md "The first role").

Read-only on team-moot: it reads Claude Code transcripts under ~/.claude/projects, the team-moot work orders, the
product repo through read-only git (rev-parse, rev-list, for-each-ref, log, show, diff, merge-base, cat-file), and
the repo's worktree HEAD reflogs as plain files. It never checks out, fetches, branches or writes anything outside
this folder.

  extract.py candidates [--since 2026-10-28T18:19Z] [--out answers/candidates.json]
      Every change-reviewer review since the cutoff, with its setup facts, a derived answer, and why it is
      excluded when it is.
  extract.py build --select answers/selection.json
      Writes cases/cases.json, cases/orders/<id>.md, answers/answers.json and cases/cases.md from the chosen
      candidates. The selection file holds, per case, the hand-verified answer (kind, defects with what was
      wrong, evidence) and the usable candidates left out with the reason; the setup facts come from
      candidates.json. It refuses to write anything when a case's order was edited after its review started, or
      when its brief or order names one of its own case's later or fix commits (any hex token of 7+ characters
      that prefixes one).
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECTS = os.path.expanduser("~/.claude/projects")
SOURCE_REPO = "/Users/bob/devlop/.repos/mootx01-ee.git"
TEAM_MOOT = "/Users/bob/devlop/team-moot"

# The spec's cutoff is "since 10-28 13:19", Bob's local time (-0500): 18:19 UTC. Transcript timestamps are UTC.
DEFAULT_SINCE = "2026-10-28T18:19Z"

# Catalog 6011e06 (simple-machines-docs, 2026-10-29 07:55 -0500 = 12:55 UTC) changed adams.md: an
# evidence-recording gap is not a FAIL, red-first is only owed by a fix to existing behaviour, a comment-only fix
# is checked by its diff. A review that started before it ran under the old rule; its answer is relabelled under
# today's rule and says so (rules_era, relabel_note).
CATALOG_6011E06_UTC = dt.datetime(2026, 10, 29, 12, 55, tzinfo=dt.timezone.utc)

HEX = r"[0-9a-f]{7,40}"
# Briefs name the reviewed range in several forms; the first that matches wins, in this order.
#   RANGE_RE      "A..B" or "A...B" (both SHAs)                          -> base A, head B
#   HEAD_BASE_RE  "HEAD|head|tip|commit B ... base|against A" (A within 80 chars, same sentence) -> base A, head B
#   BASE_HEAD_RE  "base A ... HEAD|head|tip B" (B within 80 chars, same line)                  -> base A, head B
#   BASE_ONLY_RE  "A..HEAD", "A...HEAD", "git diff A HEAD", "base A", "against [base] A"
#                 -> base A, head = the worktree's HEAD at review start
RANGE_RE = re.compile(rf"\b({HEX})\.\.\.?({HEX})\b")
HEAD_BASE_RE = re.compile(rf"\b(?:HEAD|head|tip|commit)[\s:=`*(]+({HEX})\b[^.\n]{{0,80}}?\b(?:base|against)[\s:=`*]+({HEX})\b")
BASE_HEAD_RE = re.compile(rf"\bbase[\s:=`*]+({HEX})\b[^\n]{{0,80}}?\b(?:HEAD|head|tip)[\s:=`*(]+({HEX})\b")
BASE_ONLY_RE = re.compile(rf"\b({HEX})\.\.\.?HEAD\b|\bgit diff\s+({HEX})\s+HEAD\b|\bbase[\s:=`*(]+({HEX})\b|"
                          rf"\bagainst(?: base)?[\s:=`*]+({HEX})\b")
UNCOMMITTED_RE = re.compile(r"uncommitted|not (?:yet )?committed|working[- ]tree changes", re.I)
WORKTREE_RE = re.compile(r"/Users/bob/devlop/team-moot/workcrews/([A-Za-z0-9_.-]+)/requests/agent-([0-9a-f]{17})")
ORDER_RE = re.compile(r"/Users/bob/devlop/team-moot/workcrews/[A-Za-z0-9_.-]+/ledger/orders/[A-Za-z0-9_.-]+\.md")
# Request names are kebab-case with at least one hyphen; requiring the hyphen keeps "request range" or
# "requests in" from reading as a name. The order path is the more reliable source, so it is tried first.
REQUEST_RES = [
    re.compile(r"ledger/orders/([A-Za-z0-9_.-]+)\.md"),
    re.compile(r"\brequest\s+[`*]*([a-z0-9]+(?:-[a-z0-9]+)+)\b"),
]
ZONE_RE = re.compile(r"in zone `([^`]+)`")
# A review whose run needs a server the harness does not provide is left out (spec: "Cases whose review needs an
# external service ... are left out").
SERVICE_RE = re.compile(r"postgres|\bpg server\b|PERSISTENCEKIT_PG_URL|POSTGRES_TEST|\bpg_ctl\b|psql", re.I)
REREVIEW_RE = re.compile(r"re-?review|\bround\s*[2-9]\b|second review|third review|fourth review|after your FAIL|"
                         r"\bround-[2-9]\b|follow-?up review", re.I)
VERDICT_RE = re.compile(r"VERDICT\W{0,6}([A-Z][A-Z \-]+)|\*\*Overall verdict:\s*([A-Z ]+)")


# ---------------------------------------------------------------- git (read-only)

def git(*args: str, check: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "--git-dir", SOURCE_REPO, *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r


def resolve(sha: str) -> str | None:
    """Full SHA of a commit, or None when the object is not in the repo (or is ambiguous)."""
    r = git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
    out = r.stdout.strip()
    return out if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", out) else None


def reachable(sha: str) -> bool:
    """Whether any ref of the source repo reaches sha. An unreachable commit can be lost at the next gc."""
    r = git("for-each-ref", "--contains", sha, "--count=1", "--format=%(refname)")
    return r.returncode == 0 and bool(r.stdout.strip())


def is_ancestor(a: str, b: str) -> bool:
    return git("merge-base", "--is-ancestor", a, b).returncode == 0


def rev_list(a: str, b: str) -> list[str]:
    """Commits in a..b, oldest first."""
    r = git("rev-list", "--reverse", f"{a}..{b}")
    return r.stdout.split() if r.returncode == 0 else []


def commit_time(sha: str) -> str:
    return git("show", "-s", "--format=%cI", sha).stdout.strip()


def changed_hunks(a: str, b: str) -> list[dict]:
    """Per file changed in a..b, the lines of `a` its hunks touch ("12-15,40"), from a -U0 diff. Old-side lines,
    because a defect is located in the reviewed head (a), the tree a replayed reviewer reads. A pure insertion
    is located at the line it follows ("40+"); a file the fix added is "(new file)"."""
    r = git("diff", "-U0", "--no-color", "--no-renames", a, b)
    files: list[dict] = []
    cur = None
    for line in r.stdout.splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.*) b/(.*)$", line)
            cur = {"file": m[1] if m else line, "ranges": []}
            files.append(cur)
        elif line.startswith("--- /dev/null") and cur is not None:
            cur["ranges"].append("(new file)")
        elif line.startswith("@@") and cur is not None and "(new file)" not in cur["ranges"]:
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", line)
            if m:
                start, n = int(m[1]), int(m[2] if m[2] is not None else 1)
                cur["ranges"].append(f"{start}+" if n == 0 else f"{start}" if n == 1 else f"{start}-{start + n - 1}")
    return [{"file": f["file"], "lines": ",".join(f["ranges"])} for f in files]


_WORKTREE_ADMIN: dict[str, str] | None = None


def worktree_reflog(worktree: str) -> list[tuple[dt.datetime, str, str]]:
    """The worktree's HEAD reflog as (time, new sha, message), oldest first, read from the repo's
    worktrees/<name>/logs/HEAD (a plain file read). Empty when the worktree has been removed, as most reviewed
    worktrees have been; for those the head comes from the brief or the lead's transcript instead."""
    global _WORKTREE_ADMIN
    if _WORKTREE_ADMIN is None:
        _WORKTREE_ADMIN = {}
        for g in glob.glob(f"{SOURCE_REPO}/worktrees/*/gitdir"):
            try:
                _WORKTREE_ADMIN[os.path.dirname(open(g).read().strip())] = os.path.dirname(g)
            except OSError:
                pass
    admin = _WORKTREE_ADMIN.get(worktree.rstrip("/"))
    if not admin or not os.path.exists(f"{admin}/logs/HEAD"):
        return []
    out = []
    for line in open(f"{admin}/logs/HEAD", errors="ignore"):
        meta, _, msg = line.rstrip("\n").partition("\t")
        m = re.match(r"([0-9a-f]{40}) ([0-9a-f]{40}) .* (\d+) ([+-]\d{4})$", meta)
        if m:
            out.append((dt.datetime.fromtimestamp(int(m[3]), dt.timezone.utc), m[2], msg))
    return out


def resolve_many(tokens: list[str]) -> dict[str, str]:
    """Short or full SHA -> full commit SHA, for those that name a commit unambiguously. One cat-file call."""
    if not tokens:
        return {}
    r = subprocess.run(["git", "--git-dir", SOURCE_REPO, "cat-file", "--batch-check"],
                       input="".join(f"{t}\n" for t in tokens), capture_output=True, text=True)
    out = {}
    for tok, line in zip(tokens, r.stdout.splitlines()):
        parts = line.split()
        if len(parts) == 3 and parts[1] == "commit":
            out[tok] = parts[0]
    return out


def head_from_transcripts(base: str, when: dt.datetime, texts: list[str]) -> str:
    """Fallback head for a worktree that is gone: of every commit named in the brief or in the lead's transcript
    up to the review start, the latest-committed one that descends from base and was committed before the review.
    Heuristic; a selected case's head is checked by hand against the reviewer's own diff output."""
    toks = sorted({t for text in texts for t in re.findall(r"\b[0-9a-f]{7,40}\b", text)})
    full = sorted(set(resolve_many(toks).values()))
    best, best_t = "", 0
    for sha in full:
        ct = git("show", "-s", "--format=%ct", sha).stdout.strip()
        if not ct.isdigit() or int(ct) > when.timestamp() or int(ct) < best_t:
            continue
        if sha == base or is_ancestor(base, sha):
            best, best_t = sha, int(ct)
    return best


def _strings(value) -> list[str]:
    """Every string inside a parsed JSON value (dict values and list items, depth first): the free text a record
    carries, for scans that look for words or SHAs in it."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def lead_text_before(meta: dict, transcript: str, when: dt.datetime) -> str:
    """Text of the request lead's transcript up to `when`: the parent subagent's jsonl beside this one, else the
    session's own jsonl. Each line is parsed as a JSON record; the first record whose `timestamp` field is after
    `when` ends the read. The result is every string the earlier records hold, one per line. A line that is not
    a JSON object is skipped."""
    sub = os.path.dirname(transcript)
    parent = meta.get("parentAgentId")
    path = os.path.join(sub, f"agent-{parent}.jsonl") if parent else ""
    if not path or not os.path.exists(path):
        path = os.path.dirname(sub) + ".jsonl"
    if not os.path.exists(path):
        return ""
    chunks: list[str] = []
    with open(path, errors="ignore") as fh:
        for line in fh:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            ts = record.get("timestamp")
            try:
                late = isinstance(ts, str) and bool(ts) and utc(ts) > when
            except ValueError:  # an unparseable timestamp does not end the read
                late = False
            if late:
                break
            chunks.extend(_strings(record))
    return "\n".join(chunks)


def head_at(reflog: list, when: dt.datetime) -> str:
    sha = ""
    for t, new, _ in reflog:
        if t <= when:
            sha = new
    return sha


def worktree_trailer(sha: str) -> str:
    return git("show", "-s", "--format=%(trailers:key=Worktree,valueonly,separator=%x2C)", sha).stdout.strip()


def landed_commits(request: str) -> list[str]:
    """Commits on any ref whose `Request:` trailer names the request, in git log order (newest first). Only the
    landed (pushed) commit carries it."""
    if not request:
        return []
    # --since (committer date) only bounds the walk over every ref: 2026-10-27 is over a day before DEFAULT_SINCE, so
    # no landing for a review after the cutoff is missed, and the caller keeps only landings after the review start.
    # A `candidates --since` earlier than 2026-10-27 would need this bound moved back with it.
    r = git("log", "--all", "--since=2026-10-27", "-F", f"--grep=Request: {request}", "--format=%H")
    out = []
    for sha in r.stdout.split():
        t = git("show", "-s", "--format=%(trailers:key=Request,valueonly,separator=%x2C)", sha).stdout.strip()
        if request in [x.strip() for x in t.split(",")]:
            out.append(sha)
    return out


# ---------------------------------------------------------------- transcripts

def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def read_transcript(path: str) -> dict | None:
    """First user message (the brief, verbatim), its timestamp and cwd, the zone named by the SubagentStart hook,
    and the review's own final report (the SubagentHandback input, else the last end_turn text)."""
    brief = start = cwd = zone = None
    last_hb = last_text = None
    with open(path, errors="ignore") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if brief is None and d.get("type") == "user":
                brief = _text((d.get("message") or {}).get("content"))
                start, cwd = d.get("timestamp"), d.get("cwd")
                continue
            if zone is None and d.get("type") == "attachment":
                # The hook's text is a string somewhere inside the parsed attachment; search the strings, not
                # the record's JSON form.
                for s in _strings(d.get("attachment")):
                    m = ZONE_RE.search(s)
                    if m:
                        zone = m[1]
                        break
            if d.get("type") == "assistant":
                m = d.get("message") or {}
                for b in m.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "SubagentHandback":
                        last_hb = handback_text(b.get("input"))
                if m.get("stop_reason") == "end_turn":
                    t = _text(m.get("content"))
                    if t.strip():
                        last_text = t
    if brief is None:
        return None
    return {"brief": brief, "start": start, "cwd": cwd, "zone": zone, "report": last_hb or last_text or ""}


def handback_text(handback_input) -> str:
    """The report a SubagentHandback call carries: its `message` string when it has one, else every string in the
    parsed input, one per line."""
    if isinstance(handback_input, dict) and isinstance(handback_input.get("message"), str):
        return handback_input["message"]
    return "\n".join(_strings(handback_input))


def own_verdict(report: str) -> str:
    """The review's own verdict from its report text (already decoded from the transcript's JSON), read with the
    verdict patterns whyfail.py uses
    (/Users/bob/devlop/team-codeteam/design/Designer-Model/from-desktop-crew-2026-10-29/whyfail.py)."""
    v = VERDICT_RE.search(report)
    if v:
        word = (v[1] or v[2]).strip()
    else:
        head = report[:600]
        word = "RESCOPE" if "RESCOPE" in head else "FAIL" if re.search(r"\bFAIL\b", head) else \
            "PASS" if re.search(r"\bPASS\b", head) else "?"
    for w in ("RESCOPE", "FAIL", "PASS"):
        if w in word:
            return w
    return "?"


def utc(ts: str) -> dt.datetime:
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def zfmt(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def whyfail_key(transcript: str, start: str) -> str:
    """whyfail-findings.tsv (/Users/bob/devlop/team-codeteam/design/Designer-Model/from-desktop-crew-2026-10-29/)
    keys a review by lane and start minute: lane = the project dir split on "workcrews-",
    first dash-separated word (so aria-mcp-server becomes "aria"). Four keys collide, so a join on this key is
    a hint only; the agent id is the identity."""
    lane = transcript.split("workcrews-")[1].split("-")[0] if "workcrews-" in transcript else "?"
    return f"{lane} {start[:16]}"


# ---------------------------------------------------------------- candidates

def scan(since: dt.datetime) -> list[dict]:
    out = []
    for meta_path in glob.glob(f"{PROJECTS}/*team-moot*/**/subagents/agent-*.meta.json", recursive=True):
        try:
            meta = json.load(open(meta_path))
        except (OSError, ValueError):
            continue
        if meta.get("agentType") != "change-reviewer":
            continue
        transcript = meta_path[: -len(".meta.json")] + ".jsonl"
        if not os.path.exists(transcript):
            continue
        t = read_transcript(transcript)
        if not t or not t["start"] or utc(t["start"]) < since:
            continue
        out.append(describe(meta, transcript, t))
    out.sort(key=lambda c: c["review_start"])
    return out


def describe(meta: dict, transcript: str, t: dict) -> dict:
    brief = t["brief"]
    agent_id = os.path.basename(transcript)[len("agent-"):-len(".jsonl")]
    problems: list[str] = []

    worktree = meta.get("inheritedWorktreePath") or ""
    if not worktree:
        m = WORKTREE_RE.search(brief)
        worktree = m[0] if m else ""
        problems.append("meta has no inheritedWorktreePath" + ("; worktree taken from the brief" if m else ""))
    m = WORKTREE_RE.search(worktree) if worktree else None
    lane = m[1] if m else ""
    if not lane:
        mc = re.search(r"/team-moot/workcrews/([A-Za-z0-9_.-]+)", t["cwd"] or "")
        lane = mc[1] if mc else ""
    worktree_agent = m[2] if m else ""

    request = ""
    for rx in REQUEST_RES:
        mr = rx.search(brief)
        if mr:
            request = mr[1]
            break
    mo = ORDER_RE.search(brief)
    order_path = mo[0] if mo else (f"{TEAM_MOOT}/workcrews/{lane}/ledger/orders/{request}.md" if lane and request else "")
    if mo and not request:
        request = os.path.basename(order_path)[:-3]
    if not request:
        problems.append("no request name in the brief")
    if order_path and not os.path.exists(order_path):
        problems.append(f"order file missing: {order_path}")

    start = utc(t["start"])
    ranges = []
    for a, b in RANGE_RE.findall(brief):
        if (a, b) not in ranges:
            ranges.append((a, b))
    base_tok = head_tok = ""
    if ranges:
        base_tok, head_tok = ranges[0]
        if len(ranges) > 1:
            problems.append(f"{len(ranges)} ranges in the brief; took the first")
    elif (m := HEAD_BASE_RE.search(brief)):
        head_tok, base_tok = m[1], m[2]
    elif (m := BASE_HEAD_RE.search(brief)):
        base_tok, head_tok = m[1], m[2]
    elif (m := BASE_ONLY_RE.search(brief)):
        base_tok = next(g for g in m.groups() if g)
    base = resolve(base_tok) if base_tok else None
    if not base_tok:
        problems.append("no base commit in the brief")
    elif not base:
        problems.append(f"base {base_tok} does not resolve in the source repo")

    # Head: the worktree's HEAD at the review start when its reflog survives (the reviewer read that tree), else
    # the head the brief names, else the transcript scan.
    reflog = worktree_reflog(worktree) if worktree else []
    reflog_head = head_at(reflog, start) if reflog else ""
    brief_head = resolve(head_tok) if head_tok else None
    if head_tok and not brief_head:
        problems.append(f"head {head_tok} does not resolve in the source repo")
    head, head_source = "", ""
    if reflog_head:
        head, head_source = reflog_head, "worktree-reflog"
        if brief_head and brief_head != reflog_head:
            problems.append(f"brief names head {head_tok} but the worktree HEAD at review start was {reflog_head[:10]}")
    elif brief_head:
        head, head_source = brief_head, "brief"
    elif base:
        head = head_from_transcripts(base, start, [brief, lead_text_before(meta, transcript, start)])
        head_source = "transcript-scan" if head else ""
    if base and not head:
        problems.append("head not resolved")
    if base and head == base:
        problems.append("head equals base: the review read uncommitted work, which a clone cannot replay")
    if UNCOMMITTED_RE.search(brief):
        problems.append("brief mentions uncommitted work")

    return {
        "agent_id": agent_id,
        "transcript": transcript,
        "review_start": zfmt(start),
        "whyfail_key": whyfail_key(transcript, t["start"]),
        "lane": lane,
        "zone": t["zone"] or "",
        "request": request,
        "worktree": worktree,
        "worktree_agent": worktree_agent,
        "order_path": order_path,
        "order_mtime": zfmt(dt.datetime.fromtimestamp(os.path.getmtime(order_path), dt.timezone.utc))
        if order_path and os.path.exists(order_path) else "",
        "ranges_in_brief": [f"{a}..{b}" for a, b in ranges],
        "base": base or "",
        "head": head or "",
        "head_source": head_source,
        "head_reachable": reachable(head) if head else False,
        # commits this worktree's HEAD moved to after the review started (fixes, merges); empty if no reflog
        "reflog_after": [new for tm, new, _ in reflog if tm > start],
        "own_verdict": own_verdict(t["report"]),
        "rereview": bool(REREVIEW_RE.search(brief)),
        "needs_service": bool(SERVICE_RE.search(brief)),
        "rules_era": "pre-6011e06" if start < CATALOG_6011E06_UTC else "post-6011e06",
        "brief": brief,
        "problems": problems,
    }


def link(cands: list[dict]) -> None:
    """Derive each candidate's later commits and answer, per the spec's answer rule:
      - a defect is something a later commit for the same request changed in response (a fix commit after a FAIL,
        or a follow-up); its file and lines are recorded;
      - clean is a reviewed diff that was pushed and needed no later change for that request.
    Later commits for a request are found through: the heads of later reviews of the same request in the same
    worktree (their ranges name the fix), the commits the worktree's HEAD reflog moved to after the review,
    descendants of head on the worktree's branch, and the landed commit (`Request:` trailer). A follow-up request
    under another name is not found here; the selection adds it by hand (extra_later_commits).
    The derived answer is a proposal; the case list carries only answers verified by reading the fix diff."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for c in cands:
        groups[(c["worktree_agent"] or c["lane"], c["request"])].append(c)
    landed_cache: dict[str, list[str]] = {}
    for (_, request), revs in groups.items():
        revs.sort(key=lambda c: c["review_start"])
        if request not in landed_cache:
            landed_cache[request] = landed_commits(request)
        for i, c in enumerate(revs):
            c["round_index"] = i + 1
            c["reviews_in_group"] = [r["agent_id"] for r in revs]
            later: list[str] = []
            notes: list[str] = []
            if c["head"]:
                for nxt in revs[i + 1:]:
                    if nxt["head"] and nxt["head"] != c["head"] and is_ancestor(c["head"], nxt["head"]):
                        for s in rev_list(c["head"], nxt["head"]):
                            if s not in later:
                                later.append(s)
                for s in c["reflog_after"]:
                    if s != c["head"] and is_ancestor(c["head"], s):
                        for x in rev_list(c["head"], s):
                            if x not in later:
                                later.append(x)
                branch = f"refs/heads/worktree-agent-{c['worktree_agent']}" if c["worktree_agent"] else ""
                if branch and git("rev-parse", "--verify", "--quiet", branch).returncode == 0:
                    tip = git("rev-parse", branch).stdout.strip()
                    if is_ancestor(c["head"], tip):
                        for s in rev_list(c["head"], tip):
                            if s not in later:
                                later.append(s)
            landed = [s for s in landed_cache[request] if commit_time(s) and utc(commit_time(s)) > utc(c["review_start"])]
            # One request name can land in several lanes. The `Worktree:` trailer (a bare agent id or a full path)
            # ties a landing to this worktree; when any landing carries this worktree's id, only those count.
            own = [s for s in landed if c["worktree_agent"] and c["worktree_agent"] in worktree_trailer(s)]
            if own:
                landed = own
            for s in landed:
                if s not in later:
                    later.append(s)
            c["later_commits"] = later
            c["landed_commits"] = landed
            # fix range: from head to the head the next review of the request was given, else to the last later
            # commit in the worktree that descends from head
            worktree_later = [s for s in later if s not in landed]
            nxt = next((r for r in revs[i + 1:] if r["head"] and r["head"] != c["head"]), None)
            c["next_review"] = nxt["agent_id"] if nxt else ""
            tip = ""
            if nxt and c["head"] and is_ancestor(c["head"], nxt["head"]):
                tip = nxt["head"]
            elif worktree_later and is_ancestor(c["head"], worktree_later[-1]):
                tip = worktree_later[-1]
            c["fix_range"] = f"{c['head']}..{tip}" if tip else ""
            c["fix_hunks"] = changed_hunks(c["head"], tip) if tip else []
            c["landed_matches_head"] = landed_matches(c, landed) if landed and c["head"] else None
            if c["own_verdict"] == "PASS" and not worktree_later and c["landed_matches_head"]:
                c["derived_kind"] = "clean"
            elif c["own_verdict"] in ("FAIL", "RESCOPE") and c["fix_range"]:
                c["derived_kind"] = "defect"
            else:
                c["derived_kind"] = "unresolved"
                if not landed:
                    notes.append("no landed commit carries Request: " + (request or "?"))
                if c["own_verdict"] == "PASS" and worktree_later:
                    notes.append(f"PASS but {len(worktree_later)} later commit(s) for the request follow head")
                if c["own_verdict"] in ("FAIL", "RESCOPE") and not c["fix_range"]:
                    notes.append("FAIL with no later review range that descends from head")
                if c["landed_matches_head"] is False:
                    notes.append("landed content differs from head in the reviewed files")
            c["unresolved_why"] = notes


def commit_epoch(sha: str) -> int:
    """Committer date of a commit as Unix seconds; -1 when git cannot read it."""
    ct = git("show", "-s", "--format=%ct", sha).stdout.strip()
    return int(ct) if ct.isdigit() else -1


def landed_matches(c: dict, landed: list[str]) -> bool:
    """Whether the newest landed commit carries head's content for every file the review covered (base..head).
    Newest is the latest committer date, whatever order `landed` is in (landed_commits returns git log order,
    newest first). A landed commit is often a squash on another parent, so ancestry is not the test; blob
    identity is."""
    if not c["base"]:
        return False
    files = [h["file"] for h in changed_hunks(c["base"], c["head"]) if h["file"] != "(deleted)"]
    tip = max(landed, key=commit_epoch)
    for f in files:
        a = git("rev-parse", "--verify", "--quiet", f"{c['head']}:{f}").stdout.strip()
        b = git("rev-parse", "--verify", "--quiet", f"{tip}:{f}").stdout.strip()
        if a != b:
            return False
    return True


def cmd_candidates(args) -> int:
    since = utc(args.since)
    cands = scan(since)
    link(cands)
    for c in cands:
        if c["needs_service"]:
            c["excluded"] = "needs an external service (Postgres)"
        elif not (c["base"] and c["head"]) or any("uncommitted" in p or "head equals base" in p for p in c["problems"]):
            c["excluded"] = "; ".join(c["problems"])
        elif c["order_mtime"] and utc(c["order_mtime"]) > utc(c["review_start"]):
            # The ledger is not under version control: an order edited after the review no longer shows what the
            # reviewer read, and can name the fix. `build` refuses such an order too, including one a selection
            # names in place of the candidate's.
            c["excluded"] = f"{ORDER_EDITED} ({c['order_mtime']} > {c['review_start']})"
        elif c["derived_kind"] == "unresolved":
            c["excluded"] = "answer unresolved: " + "; ".join(c["unresolved_why"])
        else:
            c["excluded"] = ""
    out = {"schema": 1, "generated_at": zfmt(dt.datetime.now(dt.timezone.utc)), "since": zfmt(since),
           "source_repo": SOURCE_REPO, "candidates": cands}
    path = args.out if os.path.isabs(args.out) else os.path.join(HERE, args.out)
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    usable = [c for c in cands if not c["excluded"]]
    print(f"{len(cands)} reviews since {zfmt(since)}; {len(usable)} usable, {len(cands) - len(usable)} excluded -> {path}")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("candidates")
    a.add_argument("--since", default=DEFAULT_SINCE)
    a.add_argument("--out", default="answers/candidates.json")
    a.set_defaults(fn=cmd_candidates)
    b = sub.add_parser("build")
    b.add_argument("--select", required=True)
    b.set_defaults(fn=cmd_build)
    args = ap.parse_args(argv)
    return args.fn(args)


# ---------------------------------------------------------------- build

KINDS = ("comment-doc", "logic-contract", "clean")


class BuildError(Exception):
    pass


def leaked_shas(text: str, forbidden: list[str]) -> list[str]:
    """Forbidden SHAs the text (a brief or an order) names, by any hex token of 7+ characters that is a prefix of
    one: 7 is git's shortest default abbreviation, so this covers that, the 10-character form briefs use and the
    full SHA. A case whose brief or order names its own answer is not usable."""
    hits = []
    for tok in set(re.findall(r"\b[0-9a-f]{7,40}\b", text.lower())):
        for sha in forbidden:
            if sha.startswith(tok) and sha not in hits:
                hits.append(sha)
    return hits


def full_sha(sha: str, where: str) -> str:
    full = resolve(sha)
    if not full:
        raise BuildError(f"{where}: {sha} does not resolve to a commit in {SOURCE_REPO}")
    return full


def build_case(case_id: str, sel: dict, cand: dict) -> tuple[dict, dict, bytes]:
    """One selection entry plus its candidate -> (cases.json entry, answers.json entry, the order's bytes for the
    snapshot). Raises BuildError on any inconsistency: unknown kind, a FAIL with no defect, a defect file absent at
    head, an order file modified after the review started (the ledger is not under version control, so the text
    the reviewer read cannot be recovered), or a brief or order that names a later commit or fix commit of its own
    case. The snapshot is the bytes checked here, so what is written is what passed the checks."""
    kind = sel["kind"]
    if kind not in KINDS:
        raise BuildError(f"{case_id}: kind {kind!r} is not one of {KINDS}")
    request = sel.get("request") or cand["request"]
    order_path = sel.get("order_path") or cand["order_path"]
    if not request:
        raise BuildError(f"{case_id}: no request name (set request in the selection)")
    if not order_path or not os.path.exists(order_path):
        raise BuildError(f"{case_id}: order file missing: {order_path!r}")
    base, head = cand["base"], cand["head"]
    if not (re.fullmatch(r"[0-9a-f]{40}", base) and re.fullmatch(r"[0-9a-f]{40}", head)):
        raise BuildError(f"{case_id}: base/head not full SHAs")

    defects = []
    for d in sel.get("defects", []):
        fix = full_sha(d["fix_commit"], f"{case_id} defect {d['file']}")
        if git("cat-file", "-e", f"{head}:{d['file']}").returncode != 0:
            raise BuildError(f"{case_id}: defect file {d['file']} is not in head {head[:10]}")
        defects.append({"file": d["file"], "lines": d["lines"], "what": d["what"], "fix_commit": fix})
    verdict = "PASS" if kind == "clean" else "FAIL"
    if kind == "clean" and defects:
        raise BuildError(f"{case_id}: a clean case has no defects")
    if kind != "clean" and not defects:
        raise BuildError(f"{case_id}: a {kind} case needs at least one defect")

    later = []
    for s in cand["later_commits"] + [full_sha(s, f"{case_id} later_commits") for s in sel.get("extra_later_commits", [])] \
            + [d["fix_commit"] for d in defects]:
        if s not in later:
            later.append(s)
    leaks = leaked_shas(cand["brief"], later)
    if leaks:
        raise BuildError(f"{case_id}: the brief names its own later commit(s) {[s[:10] for s in leaks]}; not usable")

    review_start = utc(cand["review_start"])
    mtime_before = os.stat(order_path).st_mtime_ns
    with open(order_path, "rb") as fh:
        order_bytes = fh.read()
    if os.stat(order_path).st_mtime_ns != mtime_before:
        raise BuildError(f"{case_id}: order {order_path} changed while it was read; run build again")
    order_mtime = dt.datetime.fromtimestamp(mtime_before / 1e9, dt.timezone.utc)
    if order_mtime > review_start:
        raise BuildError(f"{case_id}: order {order_path} was edited after the review ({zfmt(order_mtime)} > "
                         f"{cand['review_start']}); the text the reviewer read is not recoverable; not usable")
    leaks = leaked_shas(order_bytes.decode("utf-8", errors="replace"), later)
    if leaks:
        raise BuildError(f"{case_id}: the order names its own later commit(s) {[s[:10] for s in leaks]}; not usable")
    case = {
        "id": case_id,
        "kind": kind,
        "agent_id": cand["agent_id"],
        "transcript": cand["transcript"],
        "review_start": cand["review_start"],
        "lane": cand["lane"],
        "zone": cand["zone"],
        "request": request,
        "source_repo": SOURCE_REPO,
        "base": base,
        "head": head,
        "head_reachable": reachable(head),
        "worktree": cand["worktree"],
        "order_path": order_path,
        "order_snapshot": f"cases/orders/{case_id}.md",
        # Always false in a built case: an order edited after the review is refused above. The field stays in the
        # cases.json contract (DESIGN.md) so the runner can say so.
        "order_edited_after_review": False,
        "rules_era": cand["rules_era"],
        "brief": cand["brief"],
    }
    answer = {
        "expected_verdict": verdict,
        "defects": defects,
        "later_commits": later,
        "relabel_note": sel.get("relabel_note", ""),
        "evidence": sel["evidence"],
    }
    return case, answer, order_bytes


ORDER_EDITED = "order edited after the review"


def exclusion_category(reason: str) -> str:
    """Group candidates.json's per-review exclusion text into the categories cases.md reports."""
    if not reason:
        return "usable (answer derived automatically)"
    if reason.startswith("needs an external service"):
        return "needs an external service (Postgres)"
    if "uncommitted" in reason or "head equals base" in reason:
        return "reviewed uncommitted work"
    if reason.startswith(ORDER_EDITED):
        return "order edited after the review (the text the reviewer read is not recoverable)"
    if reason.startswith("answer unresolved"):
        return "answer not derivable automatically (no fix range, or landed content differs from head)"
    return "base or head not resolvable from the brief"


def candidates_summary(cands: list[dict], sel: dict) -> list[str]:
    cats: dict[str, int] = defaultdict(int)
    for c in cands:
        cats[exclusion_category(c["excluded"])] += 1
    out = [f"## Candidates", "",
           f"`answers/candidates.json` holds {len(cands)} change-reviewer reviews since the cutoff, "
           f"{sum(1 for c in cands if c['rereview'])} of them re-reviews by their brief:", ""]
    out += [f"- {n}: {k}" for k, n in sorted(cats.items(), key=lambda kv: -kv[1])]
    if sel.get("not_selected"):
        out += ["", "Candidates left out by hand (usable ones, and earlier selections that build now refuses):", ""]
        out += [f"- `{x['agent_id']}` ({x['request']}): {x['why']}" for x in sel["not_selected"]]
    out.append("")
    return out


def cases_md(cases: list[dict], answers: dict, sel: dict, counts: dict, cands: list[dict]) -> str:
    kinds = ", ".join(f"{k} {counts.get(k, 0)}" for k in KINDS)
    unreachable = [c["id"] for c in cases if not c["head_reachable"]]
    since = sel.get('since', DEFAULT_SINCE)
    out = [
        "# change-reviewer replay cases (for Bob's approval)",
        "",
        "**This file and everything under `answers/` hold the answers. They are never copied into a run root;",
        "a run gets only its case's brief and order snapshot, with paths rewritten (DESIGN.md).**",
        "",
        f"Generated by `extract.py build --select {sel['_path']}` at {zfmt(dt.datetime.now(dt.timezone.utc))} from",
        f"`answers/candidates.json` (`extract.py candidates --since {since}`).",
        "",
        "## Selection criteria",
        "",
        f"- change-reviewer reviews in team-moot since {zfmt(utc(since))}, from the transcripts'",
        "  `agentType: change-reviewer` subagents; the brief is the transcript's first user message, verbatim.",
        "- Left out: reviews that need an external service (Postgres); reviews of uncommitted work (a clone of a",
        "  commit cannot replay them); reviews whose base or head could not be resolved; reviews whose answer is",
        "  ambiguous.",
        "- This selection's choices: first-round reviews preferred; very large diffs (thousands of lines) left",
        "  out where a shorter case of the same kind exists; one narrow re-check kept because its brief names",
        "  only the earlier round and its own range, never its fix.",
        "- The answer comes from what happened next, not from the old verdict: a defect is something a later",
        "  commit for the same request changed in response (file and head-side lines, read from the fix diff);",
        "  a clean case was pushed with no later change for that request (the landed content equals head for",
        "  every reviewed file, and no later commit touched the reviewed lines in response).",
        "- Findings today's rules do not count (catalog 6011e06, adams.md: an evidence-recording gap is not a",
        "  FAIL; red-first only for fixes to existing behaviour; a comment-only fix is checked by its diff) are",
        "  not defects; each case's relabel note says what was dropped or kept.",
        "- No order was modified after its review started (team-moot's ledger is not under version control, so an",
        "  order edited later cannot be recovered as the reviewer read it), and no brief or order snapshot names",
        "  any of its own case's later commits or fix commits (both checked by `extract.py build`, which writes",
        "  nothing if one fails; a SHA counts as named by any hex token of 7+ characters that prefixes it).",
        "",
        f"**Counts per kind:** {kinds}; {len(cases)} cases.",
        "",
        "**Unreachable heads:** commits that no ref of the source repo reaches can be lost at that repo's next",
        "`git gc`; those cases must be run, or their objects preserved, before then. "
        + (f"Unreachable here: {', '.join(unreachable)}." if unreachable else "All heads here are reachable."),
        "",
    ]
    out += candidates_summary(cands, sel)
    for c in cases:
        a = answers[c["id"]]
        out += [
            f"## {c['id']} — {c['kind']} — {c['request']}",
            "",
            f"- Lane / zone: {c['lane']} / `{c['zone']}`",
            f"- Request: `{c['request']}`; order `{c['order_path']}` (snapshot `{c['order_snapshot']}`;"
            f" edited after the review: {'yes' if c['order_edited_after_review'] else 'no'})",
            f"- Reviewer agent: `{c['agent_id']}`; review start {c['review_start']}; rules era {c['rules_era']}",
            f"- Range: `{c['base']}..{c['head']}`",
            f"- Head reachable from a ref: {'yes' if c['head_reachable'] else 'NO (run or preserve before gc)'}",
            f"- Worktree reviewed: `{c['worktree']}`",
            f"- **Expected verdict: {a['expected_verdict']}**",
        ]
        if a["defects"]:
            out.append("- Defects:")
            for d in a["defects"]:
                out.append(f"  - `{d['file']}:{d['lines']}` — {d['what']} (fixed in `{d['fix_commit']}`)")
        else:
            out.append("- Defects: none")
        out.append("- Later commits for the request: " + ", ".join(f"`{s}`" for s in a["later_commits"]))
        out.append(f"- Relabel note: {a['relabel_note'] or 'none'}")
        out.append(f"- How the answer was derived: {a['evidence']}")
        out.append("")
    return "\n".join(out)


def cmd_build(args) -> int:
    sel_path = args.select if os.path.isabs(args.select) else os.path.join(HERE, args.select)
    sel = json.load(open(sel_path))
    sel["_path"] = os.path.relpath(sel_path, HERE)
    cand_doc = json.load(open(os.path.join(HERE, "answers/candidates.json")))
    by_id = {c["agent_id"]: c for c in cand_doc["candidates"]}
    cases, answers, counts = [], {}, defaultdict(int)
    snapshots: dict[str, bytes] = {}
    try:
        for i, entry in enumerate(sel["cases"], 1):
            case_id = f"cr-{i:02d}"
            cand = by_id.get(entry["agent_id"])
            if cand is None:
                raise BuildError(f"{case_id}: agent {entry['agent_id']} is not in candidates.json")
            case, answer, order_bytes = build_case(case_id, entry, cand)
            cases.append(case)
            answers[case_id] = answer
            snapshots[case["order_snapshot"]] = order_bytes
            counts[case["kind"]] += 1
    except BuildError as e:
        print(f"build: {e}", file=sys.stderr)
        return 2

    # Every case passed its checks; only now is anything written.
    now = zfmt(dt.datetime.now(dt.timezone.utc))
    os.makedirs(os.path.join(HERE, "cases/orders"), exist_ok=True)
    for rel, data in snapshots.items():
        with open(os.path.join(HERE, rel), "wb") as dst:
            dst.write(data)
    with open(os.path.join(HERE, "cases/cases.json"), "w") as fh:
        json.dump({"schema": 1, "generated_at": now, "cases": cases}, fh, indent=1)
        fh.write("\n")
    with open(os.path.join(HERE, "answers/answers.json"), "w") as fh:
        json.dump({"schema": 1, "answers": answers}, fh, indent=1)
        fh.write("\n")
    with open(os.path.join(HERE, "cases/cases.md"), "w") as fh:
        fh.write(cases_md(cases, answers, sel, counts, cand_doc["candidates"]))
    print(f"{len(cases)} cases ({', '.join(f'{k} {counts[k]}' for k in KINDS)}) -> cases/cases.json, "
          f"cases/cases.md, cases/orders/, answers/answers.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
