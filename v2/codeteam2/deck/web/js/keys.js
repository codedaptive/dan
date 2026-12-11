// The terminal deck's keys (app._handle) over the page's ui state, with two of its own (Bob, Q-deck-t (b), 2026-11-16):
// t shows the cursor team's agents in the agents panel, which the terminal deck lacks, and f cycles the team filter,
// the terminal's t. a and t each turn the other off. Returns { ui }, a new ui; the ui given is never changed. q has
// no meaning in a tab, so it does nothing here.
import { visible } from "./visible.js";

// The team filter after current: null (all teams), then each team in turn, then null again (app._next_filter).
function nextFilter(snap, current) {
  const names = [null, ...(snap.teams || []).map((t) => t.name)];
  const at = names.indexOf(current);
  return at < 0 ? null : names[(at + 1) % names.length];
}

export function handleKey(key, ui, snap) {
  const ids = visible(snap, ui.teamFilter).map((v) => v.id);
  switch (key) {
    case "ArrowUp":
    case "k":
      return { ui: { ...ui, cursor: Math.max(ui.cursor - 1, 0) } };
    case "ArrowDown":
    case "j":
      return { ui: { ...ui, cursor: Math.min(ui.cursor + 1, Math.max(ids.length - 1, 0)) } };
    case "Enter": {
      if (!ids.length) return { ui: { ...ui } };
      const id = ids[Math.min(ui.cursor, ids.length - 1)];
      const expanded = ui.expanded.includes(id) ? ui.expanded.filter((x) => x !== id) : [...ui.expanded, id];
      return { ui: { ...ui, expanded } };
    }
    case "a":
      return { ui: { ...ui, allAgents: !ui.allAgents, teamAgents: false } };
    case "t":
      return { ui: { ...ui, teamAgents: !ui.teamAgents, allAgents: false } };
    case "f":
      return { ui: { ...ui, teamFilter: nextFilter(snap, ui.teamFilter), cursor: 0 } };
    default:
      return { ui: { ...ui } };
  }
}
