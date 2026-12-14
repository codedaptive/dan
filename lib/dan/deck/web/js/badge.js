// A session row's one badge, the first that applies (render._badge), as [text, colour words] or null.
import { fmt } from "./fmt.js";

export function badge(s, now) {
  const f = s.flags || {};
  const m = s.mail || {};
  if (f.waiting_on_finished_child) return ["child done", "salmon bold chipped"];
  if (s.prompt_since != null || s.prompt_first_seen != null || f.permission_prompt) {
    const shown = fmt.num(f.permission_prompt_for_s), firstSeen = fmt.num(s.prompt_first_seen);
    const start = firstSeen !== null ? firstSeen : fmt.num(s.prompt_since);
    const forS = shown !== null ? shown : start === null ? null : now - start;
    return [`prompt ${fmt.dur(forS)}`, "amber"];
  }
  if (f.blocked || (s.herdr || {}).status === "blocked") return ["blocked", "salmon bold"];
  if (f.held || m.held) return [`held ${fmt.g(m.held)}`, "salmon"];
  if ((s.draft_since !== null && s.draft_since !== undefined) || f.typing) return ["typing", "amber"];
  if (s.api_error || f.api_error) return ["api error", "amber"];
  const [waiting, broadcasts] = fmt.mailCounts(m);
  if (waiting > 0) return [`✉${fmt.g(waiting)} ${fmt.dur(fmt.mailAge(m))}`, "amber"];
  if (broadcasts > 0) return [`◎${fmt.g(broadcasts)}`, "dim"];
  if (fmt.num(s.idle_exit_in_s) !== null) return [`exit ${fmt.dur(s.idle_exit_in_s)}`, "faint"];
  return null;
}
