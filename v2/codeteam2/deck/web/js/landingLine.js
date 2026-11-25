// A team's landing queue as one row (render._landing_line), in the same words:
// `queue: 3 for review (oldest 2d4h) · 1 held · promoted 12m ago`. The review count is amber and the held count
// salmon when above zero; the rest is dim.
import { fmt } from "./fmt.js";
import { h } from "./h.js";

export function landingLine(landing) {
  const waiting = fmt.num(landing.review_waiting);
  const held = fmt.num(landing.held);
  const promoted = fmt.num(landing.promoted_age_s);
  return h.row(h.span("queue: ", "dim") + h.span(fmt.g(waiting), waiting ? "amber" : "dim")
    + h.span(" for review" + (waiting ? ` (oldest ${fmt.dur(landing.review_oldest_s)})` : ""), "dim") + h.dot()
    + h.span(`${fmt.g(held)} held`, held ? "salmon" : "dim")
    + h.span(" · promoted " + (promoted === null ? "?" : `${fmt.dur(promoted)} ago`), "dim"));
}
