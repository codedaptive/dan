// The `milestones` box (render's milestones panel): a block for every team with a non-empty milestone list, in the
// order given, whether the team is up, down or HALTED. Each block is the team's name in bold and how many of its tasks
// are done, then one row per task in list order, its status glyph in colour and its subject. Empty when no team has one.
import { h } from "./h.js";

// Status to glyph and colour word; a status outside these shows as an amber `?`. Looked up as an own property, so a
// status naming an inherited Object member ("constructor", "__proto__") is outside them too.
const GLYPHS = {
  completed: ["✓", "green"],
  in_progress: ["◐", "amber"],
  pending: ["○", "dim"],
};

function block(t) {
  const done = t.milestones.filter((m) => m.status === "completed").length;
  return h.row(h.span(t.name || "?", "bold") + h.span(` ${done}/${t.milestones.length} done`, "dim"))
    + t.milestones.map((m) => {
      const [glyph, colour] = Object.hasOwn(GLYPHS, m.status) ? GLYPHS[m.status] : ["?", "amber"];
      return h.row(h.span(glyph, colour) + " " + h.esc(m.subject));
    }).join("");
}

export function milestonesPanel(teams) {
  const listed = teams.filter((t) => (t.milestones || []).length);
  return listed.length ? h.box(h.span("milestones", "dim bold"), "", listed.map(block).join(""), "edge", "milestones") : "";
}
