// The `milestones` box (render's milestones panel): a block for every team with a non-empty milestone list or a
// `task_lists` key, in the order given, whether the team is up, down or HALTED. Each block is the team's name in bold,
// how many of its tasks are done (only with milestones) and an amber `lists ?` when its task lists could not be read,
// then one row per task in list order, its status glyph in colour and its subject, then each task-list summary line
// dim and each exception line amber, verbatim. Empty when no team has a block.
import { h } from "./h.js";

// Status to glyph and colour word; a status outside these shows as an amber `?`. Looked up as an own property, so a
// status naming an inherited Object member ("constructor", "__proto__") is outside them too.
const GLYPHS = {
  completed: ["✓", "green"],
  in_progress: ["◐", "amber"],
  pending: ["○", "dim"],
};

function listRows(lists) {
  if (!lists || lists === "?") return "";
  return (lists.summary || []).map((line) => h.row(h.span(line, "dim"))).join("")
    + (lists.exceptions || []).map((line) => h.row(h.span(line, "amber"))).join("");
}

function block(t) {
  const tasks = t.milestones || [];
  const done = tasks.filter((m) => m.status === "completed").length;
  return h.row(h.span(t.name || "?", "bold")
      + (tasks.length ? h.span(` ${done}/${tasks.length} done`, "dim") : "")
      + (t.task_lists === "?" ? h.span(" lists ?", "amber") : ""))
    + tasks.map((m) => {
      const [glyph, colour] = Object.hasOwn(GLYPHS, m.status) ? GLYPHS[m.status] : ["?", "amber"];
      return h.row(h.span(glyph, colour) + " " + h.esc(m.subject));
    }).join("")
    + listRows(t.task_lists);
}

export function milestonesPanel(teams) {
  const listed = teams.filter((t) => (t.milestones || []).length || "task_lists" in t);
  return listed.length ? h.box(h.span("milestones", "dim bold"), "", listed.map(block).join(""), "edge", "milestones") : "";
}
