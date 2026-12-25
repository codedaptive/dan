from dan.hooks.zone_guard.case_patterns import case_patterns
from dan.hooks.zone_guard.closer_stdins import closer_stdins
from dan.hooks.zone_guard.function_bodies import function_bodies
from dan.hooks.zone_guard.group_redirects import group_redirects
from dan.hooks.zone_guard.judge_unquoted_substitutions import judge_unquoted_substitutions
from dan.hooks.zone_guard.other_readings import other_readings
from dan.hooks.zone_guard.pipe_stdins import pipe_stdins
from dan.hooks.zone_guard.piped_segments import piped_segments
from dan.hooks.zone_guard.process_substitution import process_substitution
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.stdin_file import PIPED, stdin_file
from dan.hooks.zone_guard.strip_keywords import strip_keywords


def _stdins(stdin, group, fed, direct, extra):
    """The stdins a segment is judged under, each once, in order: its group's stdin, else `stdin` unless a pipe feeds
    it directly (`direct`); then `fed`, the stdins its pipes give; then `extra`."""
    own = [] if direct and group is None else [stdin if group is None else group]
    return list(dict.fromkeys(own + fed + extra))


def judge_segments(ctx, toks, cwd, stdin, judge, carry):
    """Judges each segment of the command line `toks`, run from `cwd` with stdin `stdin` (stdin_file's answer), in
    order, through `judge(segment, cwd, stdin)`, which raises on a refusal and returns the folder the shell is in
    after the segment. Each segment is judged with its leading shell keywords stripped, except noglob, which
    strip_prefix reads as a wrapper (strip_keywords: `then rm f` is judged as `rm f`); a segment left empty is skipped,
    and stays in the lists walked beside segments() so they stay aligned by index. A segment that is only a case header
    or pattern list (case_patterns) runs nothing: it is judged as an empty command, which refuses nothing and leaves
    the folder as it is, but gives `judge` the folder and stdins a `$( )` in it runs under. The inner command of each
    of its process substitutions (process_substitution) is judged too, from the same folder, with stdin None. Each
    segment is judged under each of its other_readings too, and under each stdin it may have before its own redirects, which
    stdin_file reads inside `judge`:
    - inside brace groups or subshells with a stdin redirect after their closing bracket (group_redirects), that
      redirect, read from the folder the shell was in when the group started; an inner group's wins over an outer's;
    - else `stdin`;
    - and, when pipes feed it or may (piped_segments), each stdin pipe_stdins gives for each pipe's source (the
      files of a plain `cat FILE...` whose files but the last end in a newline, read from the folder that segment
      started in, else PIPED): alone in place of `stdin` when a pipe feeds it directly, else beside `stdin`, and
      beside a group's stdin;
    - and, as a net under group_redirects, which matches brackets on quote-stripped tokens (`echo ")"` closes a
      subshell early), each stdin closer_stdins finds after any
      closing bracket on the line, read from the folder the line starts in. Only patch and git apply read stdin, and
      their own redirect still wins inside stdin_file, so this over-judges only a patch or git apply with no stdin
      redirect of its own on a line that has a group redirect it is not inside;
    - and, from the line's first shell function definition to its end (function_bodies), PIPED: the shell runs a
      function's body with whatever stdin each call gets, which the guard cannot read. Brackets are not matched
      there either, which over-judges only a patch or git apply with no stdin redirect of its own after the body.
    `carry(segment, folder)` receives each segment, its keywords stripped, and the folder it starts in, once all its
    readings have been judged, so what it exports reaches only later segments.
    After all the segments, each command holding an unquoted `$( )` span, whose words after the `)` segments() splits
    into a segment of their own, is judged once more through inner_git with those words
    (judge_unquoted_substitutions), from the folder it starts in."""
    extra = closer_stdins(ctx, toks, cwd)
    segs = segments(toks)
    starts = []
    for seg, groups, piped, body, pattern in zip(segs, group_redirects(toks), piped_segments(toks),
                                                 function_bodies(toks), case_patterns(toks)):
        starts.append(cwd)
        seg = strip_keywords(seg)
        if not seg:
            continue
        if pattern:
            seg = []
        group = None
        for first, redirects in groups:
            group = stdin_file(ctx, redirects, starts[first], group)
        for inner in process_substitution(seg):
            judge(inner, cwd, None)
        sources, direct = piped
        fed = [sin for source in sources for sin in pipe_stdins(ctx, source, segs, starts)]
        for sin in _stdins(stdin, group, fed, direct, extra + [PIPED] if body else extra):
            for other in other_readings(seg):
                judge(other, cwd, sin)
            here = judge(seg, cwd, sin)
        carry(seg, cwd)
        cwd = here
    judge_unquoted_substitutions(ctx, toks, starts)
