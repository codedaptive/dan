// The `tokens saved (upper bound)` box (render's savings panel, savings_panel_rows): one block per day of
// snap.savings in the order given, the day in bold, then one row per team with its total (green at or above zero,
// salmon below) and its saving from each tool, ts, cctao and ccwuji, or `-` for a tool with no line that day. Empty
// when days is not a non-empty array.
import { fmt } from "./fmt.js";
import { h } from "./h.js";

const TOOLS = ["ts", "cctao", "ccwuji"];

// savings_panel_rows._tok: `?` for a non-number, else a sign and a magnitude rounded half up with integers, as the
// terminal rounds, so both print the same text below 2**53 (toFixed and Python's format do not agree on ties: 12.5 is 13 and 12).
function tok(x) {
  if (fmt.num(x) === null) return "?";
  const a = Math.abs(x);
  let magnitude;
  if (a >= 1000) {
    const tenths = Math.floor(a / 100 + 0.5);
    magnitude = `${Math.floor(tenths / 10)}.${tenths % 10}k`;
  } else {
    magnitude = String(Math.floor(a + 0.5));
  }
  return x < 0 && magnitude !== "0" ? `-${magnitude}` : magnitude;
}

// A tool counts only as an own property of tools, so an inherited Object member ("constructor", "__proto__") or a
// prototype's value is not one.
function teamRow(t) {
  const tools = fmt.mapping(t.tools);
  const cells = TOOLS.map((tool) => h.span(` ${tool} `, "dim") + h.span(Object.hasOwn(tools, tool) ? tok(tools[tool]) : "-"));
  return h.row(h.span(fmt.cap(t.team || "?", 12)) + " "
    + h.span(tok(t.total), t.total < 0 ? "salmon" : "green") + cells.join(""));
}

const dayBlock = (d) => h.row(h.span(d.day, "bold")) + fmt.dicts(d.teams).map(teamRow).join("");

export function savingsPanel(days) {
  if (!Array.isArray(days) || !days.length) return "";
  return h.box(h.span("tokens saved (upper bound)", "dim bold"), "", fmt.dicts(days).map(dayBlock).join(""), "edge", "savings");
}
