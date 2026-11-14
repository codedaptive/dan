// A panel's height in rows of --row, counted from its markup, for place(): each line element (class starting with
// row, srow or mrow) is one row, and a wrap row counts as one line though it may wrap onto more. Each boxed section
// adds 1.5: its header edge, padding and border take about a row and a half of --row.
const BOX = /<section class="box/g;
const LINE = /class="(?:row|srow|mrow)/g;

export function rowsOf(markup) {
  return 1.5 * (markup.match(BOX) || []).length + (markup.match(LINE) || []).length;
}
