from zone_guard.closer_stdins import closer_stdins
from zone_guard.group_redirects import group_redirects
from zone_guard.other_readings import other_readings
from zone_guard.piped_segments import piped_segments
from zone_guard.segments import segments
from zone_guard.stdin_file import UNREAD, stdin_file


def judge_segments(toks, cwd, stdin, judge):
    """Judges each segment of the command line `toks`, run from `cwd` with stdin `stdin` (stdin_file's answer), in
    order, through `judge(segment, cwd, stdin)`, which raises on a refusal and returns the folder the shell is in
    after the segment. Each segment is judged under each of its other_readings too, and under each stdin it may have
    before its own redirects, which stdin_file reads inside `judge`:
    - inside brace groups or subshells with a stdin redirect after their closing bracket (group_redirects), that
      redirect, read from the folder the shell was in when the group started; an inner group's wins over an outer's;
    - else `stdin`;
    - and UNREAD when a pipe feeds it or may (piped_segments): alone in place of `stdin`, beside a group's stdin;
    - and, as a net under group_redirects, which matches brackets on quote-stripped tokens (`echo ")"` closes a
      subshell early) and reads a `{` after a keyword (`then {`) as a word, each stdin closer_stdins finds after any
      closing bracket on the line, read from the folder the line starts in. Only patch reads stdin, and its own
      redirect still wins inside stdin_file, so this over-judges only a patch with no stdin redirect of its own on
      a line that has a group redirect it is not inside."""
    extra = closer_stdins(toks, cwd)
    starts = []     # the folder each segment starts in
    for seg, groups, piped in zip(segments(toks), group_redirects(toks), piped_segments(toks)):
        starts.append(cwd)
        group = None    # stays None only when no group around seg has a stdin redirect
        for first, redirects in groups:
            group = stdin_file(redirects, starts[first], group)
        stdins = ([] if piped and group is None else [stdin if group is None else group]) + ([UNREAD] if piped else [])
        for sin in stdins + [s for s in extra if s not in stdins]:
            for other in other_readings(seg):
                judge(other, cwd, sin)
            here = judge(seg, cwd, sin)
        cwd = here
