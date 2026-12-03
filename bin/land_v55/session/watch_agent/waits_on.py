host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time

# A build-queue job's ticket as zone-tool prints it: date, time and six hex digits.
TICKET = host.re.compile(r"\d{8}-\d{6}-[0-9a-f]{6}")
OUTPUT = host.re.compile(r"Output is being written to: (\S+)")


def _output_of(result):
    """The text of the output file a background command's result names, or "" when there is none yet."""
    named = OUTPUT.search(result or "")
    path = host.Path(named.group(1).rstrip(".")) if named else None
    return path.read_text(errors="replace") if path and path.is_file() else ""


def waits_on(block, result, children, seen):
    """What one tool call waits on: the child helper it started, named with that child's own state; else its command,
    with the build-queue ticket the command, or the output file its result names, carries."""
    if block.get("id") in children:
        return host.child_state(children[block["id"]], seen)[1]
    inputs = block.get("input") or {}
    command = inputs.get("command") or inputs.get("description") or ""
    ticket = TICKET.search(command) or TICKET.search(_output_of(result))
    return f"{block.get('name')} `{command}`" + (f", ticket {ticket.group()}" if ticket else "")
