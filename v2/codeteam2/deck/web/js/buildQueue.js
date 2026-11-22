// One queue's part of BUILDS (render._build_rows per queue), as pieces builds.js lays out in one column or two: the
// label row (the queue's label in teal bold), the head (label, runner line, teams row, class chips), the running and
// queued jobs, and the wait rows (over min(24 h, queue.toml retention_hours), printed `waits <window_h>h`). shown is
// whether the queue has a section at all: running or queued jobs, a class with waits, or a live runner.
import { fmt } from "./fmt.js";
import { h } from "./h.js";
import { teamsRow } from "./teamsRow.js";

function runnerLine(runner) {
  if (runner.state !== "live") {
    const beat = runner.state === "stale" ? ` (last beat ${fmt.dur(runner.beat_age_s)} ago)` : "";
    return h.span(`no live runner${beat}`, "amber");
  }
  const used = fmt.num(runner.used);
  const budget = fmt.num(runner.budget);
  const swap = fmt.num(runner.swap);
  const line = h.span("budget", "dim") + " " + h.bar(used, budget, "green") + " "
    + h.span(`${fmt.g(used === null ? null : Math.floor(used + 0.5))}/${fmt.g(budget)}`, "bold") + h.span("   swap", "dim") + " ";
  if (swap === null) return line + h.span("?", "amber");
  return line + h.bar(swap, 1, runner.swap_hold === true ? "salmon" : "green") + " " + h.span(`${(swap * 100).toFixed(0)}%`, "dim");
}

function chip(c) {
  const ceiling = c.ceiling === 0 ? "∞" : fmt.g(c.ceiling);
  return `<span class="chipline">${h.span(c.class || "?", "teal bold")} ${h.span(`${fmt.dicts(c.running).length}/${ceiling}`, "dim")}</span>`;
}

function waits(c) {
  const w = fmt.mapping(c.waits);
  return (fmt.num(w.n) || 0) > 0 ? h.row(h.span(`waits ${fmt.g(w.window_h)}h · ${c.class || "?"} · ${fmt.g(w.n)} · `
    + `med ${fmt.dur(w.median_s)} · max ${fmt.dur(w.max_s)}`, "dim")) : "";
}

export function buildQueue(snapQueue) {
  const q = fmt.mapping(snapQueue);
  const runner = fmt.mapping(q.runner);
  const classes = fmt.dicts(q.classes);
  const running = classes.flatMap((c) => fmt.dicts(c.running));
  const queued = classes.flatMap((c) => fmt.dicts(c.queued));
  const waitRows = classes.map(waits).join("");
  const label = h.row(h.span(q.label, "teal bold"));
  return {
    shown: Boolean(running.length || queued.length || waitRows || runner.state === "live"),
    label,
    head: label + h.row(runnerLine(runner)) + teamsRow(runner) + h.row(classes.map(chip).join(""), "chips"),
    running,
    queued,
    waits: waitRows,
  };
}
