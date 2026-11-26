// DISK (render._disk): one body row, the volume's free space; no caption.
import { freeSpace } from "./freeSpace.js";
import { h } from "./h.js";

export function disk(snap) {
  return h.box(h.span("DISK", "blue bold"), "", h.row(freeSpace(snap)), "edge", "disk");
}
