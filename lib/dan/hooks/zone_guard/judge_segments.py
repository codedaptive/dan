from collections.abc import Callable, Iterable

from dan.hooks.zone_guard.closer_stdins import closer_stdins
from dan.hooks.zone_guard.commands_ahead import commands_ahead
from dan.hooks.zone_guard.function_bodies import function_bodies
from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.group_redirects import group_redirects
from dan.hooks.zone_guard.holder_redirects import holder_redirects
from dan.hooks.zone_guard.judge_unquoted_substitutions import judge_unquoted_substitutions
from dan.hooks.zone_guard.loop_condition import loop_condition
from dan.hooks.zone_guard.matched_groups import matched_groups
from dan.hooks.zone_guard.other_readings import other_readings
from dan.hooks.zone_guard.pipe_stdins import pipe_stdins
from dan.hooks.zone_guard.piped_segments import piped_segments
from dan.hooks.zone_guard.process_substitution import process_substitution
from dan.hooks.zone_guard.segment_command import SegmentCommand
from dan.hooks.zone_guard.stdin_file import PIPED, UNREAD, stdin_file


def _stdins(stdin, group, fed, direct, enclosed, extra):
    own = [] if (direct or enclosed) and group is None else [stdin if group is None else group]
    if own == [None] and PIPED in fed:
        return list(dict.fromkeys(fed + own + extra))
    return list(dict.fromkeys(own + fed + extra))


def _held_stdins(ctx, seg, cwd, inputs, following):
    """The stdins the substitutions `seg` holds may read: `inputs`, each file UNREAD when `seg` redirects its own stdin,
    in its words or after the `)` of an unquoted `$( )` it holds (`following`, holder_redirects)."""
    tails = following if seg[-1].endswith("$") else []
    if all(stdin_file(ctx, part, cwd) is None for part in (seg, *tails)):
        return inputs
    return [UNREAD if sin else sin for sin in inputs]


def _holds_substitution(seg):
    return any("$(" in word or "`" in word or word.endswith(("$", "<(", ">(")) for word in seg)


def _judge_process(seg, cwd, stdins, judge):
    opens = [i for i, token in enumerate(seg) if token in ('<(', '>(')]
    for start, stop in zip(opens, opens[1:] + [len(seg)]):
        inputs = stdins if seg[start] == '<(' else []
        for inner in process_substitution(seg[start:stop]):
            for sin in inputs or [None]:
                judge(inner, cwd, sin)


def _openers(toks, matched):
    for start, end, first, last in matched:
        if not start or toks[start] != '(' or first > last:
            continue
        word = toks[start - 1]
        if word.endswith('$') or GLOB_CHARS.intersection(word):
            yield word, end, first - 1, last + 1


def _fragment(toks, pos):
    if pos >= len(toks):
        return False
    word = toks[pos]
    if toks[pos + 1:pos + 2] == ['(']:
        return word == '$' or bool(GLOB_CHARS.intersection(word))
    return word.startswith('$(') and word.endswith(')')


def _expansions(toks, matched, commands):
    holders, fragments = set(), set()
    for word, end, holder, tail in _openers(toks, matched):
        if word.endswith('$'):
            holders.add(holder)
        if commands[holder].has_program and _fragment(toks, end + 1) and len(commands[tail].seg) == 1:
            fragments.add(tail)
    return holders, fragments


def _judge_inputs(ctx, earlier, seg, cwd, inputs, judge):
    with commands_ahead(ctx, earlier or _holds_substitution(seg)):
        _judge_process(seg, cwd, inputs, judge)
        here = cwd
        for sin in inputs:
            for other in other_readings(seg):
                judge(other, cwd, sin)
            here = judge(seg, cwd, sin)
        return here


def judge_segments(ctx, toks: list[str], cwd: str | None, stdin: object, judge: Callable,
                   enclosed: Iterable[bool]) -> list[list[object]]:
    stdins = []
    extra = closer_stdins(ctx, toks, cwd)
    commands = SegmentCommand.line(toks)
    starts = []
    matched = matched_groups(toks)
    holders, fragments = _expansions(toks, matched, commands)
    loop = loop_condition(toks)
    earlier = False
    for command, groups, piped, body, inside in zip(
        commands, group_redirects(toks, matched), piped_segments(toks), function_bodies(toks), enclosed
    ):
        earlier = earlier or len(starts) == loop
        starts.append(cwd)
        seg = command.seg
        if not seg or len(starts) - 1 in fragments:
            stdins.append([])
            continue
        group = None
        for first, redirects in groups:
            group = stdin_file(ctx, redirects, starts[first], group)
        sources, direct = piped
        fed = pipe_stdins(ctx, sources, commands, starts, command)
        inputs = _stdins(stdin, group, fed, direct, inside, extra + [PIPED] if body else extra)
        stdins.append(_held_stdins(ctx, seg, cwd, inputs, holder_redirects(toks, matched, len(starts))))
        here = _judge_inputs(ctx, earlier, seg, cwd, inputs, judge)
        earlier = earlier or len(starts) - 1 not in holders
        extra.extend(command.later_stdins(ctx, cwd, sources, commands))
        cwd = here
    judge_unquoted_substitutions(ctx, toks, starts, stdins)
    return stdins
