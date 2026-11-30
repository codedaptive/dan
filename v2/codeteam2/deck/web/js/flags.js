// Every flag that applies to a session, for the focus box (render._flags), as [text, colour words] pairs.
import { fmt } from "./fmt.js";

export function flags(s, now) {
  const f = s.flags || {};
  const parts = [];
  if (f.waiting_on_finished_child) parts.push(["child done", "salmon bold"]);
  if (s.prompt_since != null || s.prompt_first_seen != null || f.permission_prompt) {
    const shown = fmt.num(f.permission_prompt_for_s), firstSeen = fmt.num(s.prompt_first_seen);
    const start = firstSeen !== null ? firstSeen : fmt.num(s.prompt_since);
    const forS = shown !== null ? shown : start === null ? null : now - start;
    parts.push([`permission prompt ${fmt.dur(forS)}`, "amber"]);
  }
  if (f.blocked || (s.herdr || {}).status === "blocked") parts.push([`blocked ${fmt.dur(f.blocked_for_s)}`, "salmon bold"]);
  if ((s.draft_since !== null && s.draft_since !== undefined) || f.typing) parts.push(["typing", "amber"]);
  if (s.api_error || f.api_error) parts.push(["api error", "amber"]);
  if (fmt.num(s.idle_exit_in_s) !== null) parts.push([`exit ${fmt.dur(s.idle_exit_in_s)}`, "faint"]);
  return parts;
}
