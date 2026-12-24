import os

from dan.hooks.zone_guard.orc_package_refusal import orc_package_refusal
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.crew_zone_folder import crew_zone_folder
from dan.hooks.zone_guard.crew_zone_refusal import crew_zone_refusal
from dan.hooks.zone_guard.generated_write import generated_write
from dan.hooks.zone_guard.guard_allow import guard_allowed
from dan.hooks.zone_guard.is_allow_file import is_allow_file
from dan.hooks.zone_guard.lane_refusal import lane_refusal
from dan.hooks.zone_guard.refuses_write import refuses_write
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.staff_refusal import staff_refusal
from dan.hooks.zone_guard.write_target import write_target


def check_write(ctx, path, cwd, how, literal=False, destructive=False):
    """Refuse a write (the Write and Edit tools, or a shell write) to path, read against cwd. A `literal` path (a tool's
    file_path, which no shell expands) is judged as written. For a shell word, write_target gives the paths to
    judge: each word its braces expand to, a pattern read as the files it matches, and
    for a word whose braces expand the word read with its braces kept (literal_paths, judged as it stands, a pattern
    in it matching nothing not refused); for a lane it refuses a word it cannot read (an unknown `$`, a backtick, a pattern that matches nothing,
    a recursive pattern past glob_matches' cap, braces past brace_words' limit) and a pattern that could name the
    allow list or a folder above it (Orc #15471). Each path is then judged on its own (_check_one): a lane is refused
    a relative one when cwd is unknown (after `cd $VAR`, a cd given several dirs, under sudo -i or sudo -R), since it
    may name any file (Orc #15525); the orchestrator's zone leaves it alone unless it holds a NUL byte. A NUL byte in a
    path the orchestrator's zone would leave unjudged raises ValueError, here and in write_target, as resolve raises
    it for a path it reads; decide refuses it (unreadable_input). A known path that is, or destructively contains, a
    workshop file (the manifest's workshop_files) is refused first, to every session but the designer's and the docs
    seat's, the orchestrator's zone included, whatever else would let it through (workshop_refusal, SPEC v5.5 §23); so
    is a request's SPEC or INTERFACE file, except for the designer and, for SPEC only, the docs seat
    (docs_files_refusal, SPEC v5.5 §26). Only the orchestrator writes hand-step records. A lane (the orchestrator's zone,
    ORC_ZONE, aside) is refused the team's allow list file wherever a path the guard reads lies, a hard link in a free path or its own zone included (is_allow_file, Orc #14673).
    Otherwise a path refuses_write refuses, except a generated file its v5.5 request may carry (generated_write, SPEC
    v5.5 §18) and a path the team's allow list lists for its writes (guard_allow)."""
    if literal:
        if path:
            _check_one(ctx, path, cwd, how, destructive)
        return
    for p in write_target(ctx, path, cwd, how):
        _check_one(ctx, p, cwd, how, destructive)


def _check_one(ctx, path, cwd, how, destructive):
    """check_write's rules for one known path, whose braces, if any, are literal characters."""
    if cwd is None and not os.path.isabs(ctx.expand(path)):
        if ctx.ORC_ZONE:
            if "\0" in path:
                raise ValueError(f"{how} {path!r}: a path holding a NUL byte")
            return
        deny(f"{how} `{path}`: a relative path in a folder the guard cannot know (after a cd it cannot read, or under "
             f"sudo -i or sudo -R); write the path out, or make the change with the Edit tool")
    p = resolve(ctx, path, cwd)
    why = staff_refusal(ctx, p, destructive)
    if why:
        deny(f"{PKG_ROUTE}{how} {why}")
    if ctx.ORC_ZONE:
        why = orc_package_refusal(ctx, p, ctx.manifest, str(ctx.CT_HOME))
        if why:
            deny(f"{how} `{p}`: {why}")
    elif is_allow_file(ctx, p):
        deny(f"{how} `{p}`: the team's allow list (team/guard-allow.toml) is the orchestrator's to edit (Orc #14673)")
    elif crew_zone_folder(ctx, p):
        deny(crew_zone_refusal(ctx, f"{how} `{p}`", cwd))
    elif refuses_write(ctx, p) and not generated_write(ctx, p) and not guard_allowed(ctx, p, "write"):
        deny(lane_refusal(ctx, f"{how} `{p}`", p), ask=(p, "write"))
