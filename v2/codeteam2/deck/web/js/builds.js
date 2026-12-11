// BUILDS · queue (render._build_box): the job strip (running green, queued grey) and the counts, both totals over
// every queue, then each queue in list order that has a section (running or queued jobs, a class with waits, or a
// live runner): its label row, runner line (budget and swap), teams row (a live runner with teams only), class
// chips, running jobs, queued jobs and wait rows (24 h at most). The warms come last. The right caption is the total jobs. Empty
// unless some queue has a section or warms exist. In a middle column at least WIDE px wide with jobs queued, the
// body is two columns: on the left the strip, counts, each shown queue's section without its queued jobs, then the
// warms; on the right, each queue with queued jobs as its label row then its queued jobs #1..#n. Narrower (or no
// width given, or nothing queued), one column with each queue's queued jobs after its running ones.
import { buildJobs } from "./buildJobs.js";
import { buildQueue } from "./buildQueue.js";
import { fmt } from "./fmt.js";
import { h } from "./h.js";
import { rowsOf } from "./rowsOf.js";

// Worktree tails in the warm rows are capped as PATH_CAP in render/_build_rows.py.
const PATH_CAP = 14;
// Two columns from a middle column this wide: panels.css's 390px left track, its 16px gap and a right track of at
// least 390px (796px) fit in an 820px column less the box's 18px of border and padding.
const WIDE = 820;

// The two columns side by side; data-rows is the taller column's rows, which rowsOf counts for the split.
function split(left, right) {
  return `<div class="split" data-rows="${Math.max(rowsOf(left), rowsOf(right))}">`
    + `<div class="split-l">${left}</div><div class="split-r">${right}</div></div>`;
}

export function builds(snapBuilds, motion, width) {
  const b = fmt.mapping(snapBuilds);
  const queues = fmt.dicts(b.queues).map(buildQueue).filter((q) => q.shown);
  const warms = fmt.dicts(b.warms);
  if (!(queues.length || warms.length)) return "";
  const running = queues.flatMap((q) => q.running);
  const queued = queues.flatMap((q) => q.queued);
  const sweep = motion && running.length ? " sweep" : "";
  const strip = running.map(() => `<i class="bg-green${sweep}"></i>`).join("") + queued.map(() => '<i class="bg-faint"></i>').join("");
  const head = h.row(`<span class="strip">${strip}</span>`)
    + h.row(h.span("■", "green") + " " + h.span(`${running.length} running`, "green") + "   "
      + h.span("■", "dim") + " " + h.span(`${queued.length} queued`, "dim"));
  const warmRows = warms.map((w) => h.row(h.span(`warm ${w.state || "?"} ${fmt.dur(w.elapsed_s)} ${fmt.tail(w.worktree, PATH_CAP)}`, "dim"))).join("");
  const body = width >= WIDE && queued.length
    ? split(head + queues.map((q) => q.head + buildJobs(q.running, []) + q.waits).join("") + warmRows,
      queues.filter((q) => q.queued.length).map((q) => q.label + buildJobs([], q.queued)).join(""))
    : head + queues.map((q) => q.head + buildJobs(q.running, q.queued) + q.waits).join("") + warmRows;
  return h.box(h.span("BUILDS · queue", "green bold"), h.span(`${running.length + queued.length} jobs`, "dim"), body, "green", "builds");
}
