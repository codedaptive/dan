// A team's milestone list (milestone_rows.milestone_rows): a header row with how many tasks are done, then one row
// per task in list order, its status glyph in colour and its subject. No list, or an empty one: nothing.
import { h } from "./h.js";

// Status to glyph and colour word; a status outside these shows as an amber `?`.
const GLYPHS = {
  completed: ["✓", "green"],
  in_progress: ["◐", "amber"],
  pending: ["○", "dim"],
};

export function milestoneRows(t) {
  const tasks = t.milestones || [];
  if (!tasks.length) return "";
  const done = tasks.filter((m) => m.status === "completed").length;
  return h.row(h.span(`milestones ${done}/${tasks.length} done`, "dim"))
    + tasks.map((m) => {
      const [glyph, colour] = GLYPHS[m.status] || ["?", "amber"];
      return h.row(h.span(glyph, colour) + " " + h.esc(m.subject));
    }).join("");
}
