# The comment-only section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-4).
# Over 150 lines until land-4 splits it into one file per symbol: land-2 moved the section whole.

# ---------------------------------------------------------------- comment-only (D412)
# Bob, 2026-11-13 (creator #4152): a work order whose every changed file differs from its base only in comments lands
# as docs-only does: no compile, no tests, no recheck; Kong still reviews it and validation still runs. Detected from
# the files, never from a flag. Comments a tool reads stay code, as Bob's request named them: Rust doc comments
# holding a code block (doc tests), Swift doc comments with a compiled snippet (@Snippet; Swift compiles no other
# block in a doc comment, so a ``` fence there is prose: D529), Python docstrings (strings) and the directive comments
# below. A file in a language with no rule here is never
# comment-only: it counts as code.

PY_DIRECTIVE = re.compile(r"type:|noqa|pragma|pylint:|mypy:|pyright:|ruff:|fmt:|isort:|yapf:|nosec|pyre-", re.I)
PY_CODING = re.compile(r"^[ \t\f]*#.*?coding[:=]")
C_DIRECTIVE = re.compile(r"swiftlint:|swift-format-ignore|sourcery:|periphery:|rustfmt:|clippy:")
DOC_CODE = {"rust": re.compile(r"```|~~~|@Snippet|^[ \t]*(?:///|//!|\*)[ \t]*(?: {4}|\t)\S", re.M),
            "swift": re.compile(r"@Snippet")}
RUST_CHAR = re.compile(r"'(?:[^'\\\n]|\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]{1,6}\}|.))'")
RUST_RAW = re.compile(r'r(#*)"')
SWIFT_OPEN = re.compile(r'(#*)("""|"|/)')
LINE_DOC = {"rust": ("///", "//!"), "swift": ("///",)}


def no_build_label(kind: str) -> str:
    return f"{kind}: no build, no tests"


def moves_label(moves: list[dict]) -> str:
    """A test-move landing's label (D576): where its moved tests next run."""
    if any(move["group"] == "integration" for move in moves):
        return "test-move: no build; the moved tests run in the integration step"
    return "test-move: no build; the moved tests run at Stage 6"


def member_label(rec: dict, kind: str) -> str:
    """The no-build label on one member's record in a set that skipped its build."""
    if kind == "test-move":
        return moves_label(rec["moved_tests"])
    return no_build_label(kind if kind == "comment-only" else "docs-only")


def set_label(members: list[tuple[dict, str | None]]) -> str | bool:
    """A set's label: False when any member builds, since a member built with the others says nothing (D412);
    else test-move's when any member moved tests (D576), comment-only's when any member is, else docs-only's."""
    kinds = [kind for _, kind in members]
    if not all(kinds):
        return False
    if "test-move" in kinds:
        return moves_label([move for rec, _ in members for move in rec.get("moved_tests", [])])
    return no_build_label("comment-only" if "comment-only" in kinds else "docs-only")


def python_code(text: str) -> str:
    """Python's tokens without comments or the line breaks that end no statement. Docstrings are strings and stay;
    so does a comment a tool reads: a #! line, a coding line, type:, noqa, pragma and the linters' own."""
    kept = []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.NL:
            continue
        if tok.type == tokenize.COMMENT and not (
                PY_DIRECTIVE.search(tok.string) or tok.start == (1, 0) and tok.string.startswith("#!")
                or tok.start[0] <= 2 and PY_CODING.match(tok.line)):
            continue
        kept.append(f"{tokenize.tok_name[tok.type]} {'' if tok.type == tokenize.NEWLINE else tok.string}")
    return "\n".join(kept)


def _squash(pieces: list[tuple[bool, str]]) -> str:
    """Join scanned pieces: kept ones (strings, doc comments that hold code) verbatim; in code, a run of whitespace
    becomes one newline if it held one, else one space, so a removed comment line leaves no trace."""
    out_, code = [], []
    for keep, text in [*pieces, (True, "")]:
        if not keep:
            code.append(text)
            continue
        out_.append(re.sub(r"\s+", lambda m: "\n" if "\n" in m.group() else " ", "".join(code)))
        out_.append(text)
        code = []
    return "".join(out_).strip()


def _block_end(text: str, i: int) -> int:
    """The end of the nested /* */ comment that starts at i (Rust and Swift both nest them)."""
    depth, j = 0, i
    while j < len(text):
        if text.startswith("/*", j):
            depth, j = depth + 1, j + 2
        elif text.startswith("*/", j):
            depth, j = depth - 1, j + 2
            if not depth:
                return j
        else:
            j += 1
    raise ValueError("unterminated block comment")


def _line_end(text: str, i: int) -> int:
    end = text.find("\n", i)
    return len(text) if end < 0 else end


def _line_doc(text: str, i: int, lang: str) -> str | None:
    """The doc marker of the // comment at i: Rust's /// (not ////) and //!, Swift's /// (any longer run too)."""
    for mark in LINE_DOC[lang]:
        if text.startswith(mark, i) and not (lang == "rust" and mark == "///" and text.startswith("////", i)):
            return mark
    return None


def _block_doc(text: str, i: int) -> bool:
    return (text.startswith("/**", i) and not text.startswith(("/***", "/**/"), i)) or text.startswith("/*!", i)


def _rust_string(text: str, i: int) -> int | None:
    """The end of a string or char literal that starts at i, or None when none starts there."""
    c = text[i]
    if c == '"':
        j = i + 1
        while j < len(text):
            if text[j] == "\\":
                j += 2
            elif text[j] == '"':
                return j + 1
            else:
                j += 1
        raise ValueError("unterminated string")
    if c == "'":
        m = RUST_CHAR.match(text, i)
        return m.end() if m else None                 # no match: a lifetime's quote, which is code
    if c == "r" and (m := RUST_RAW.match(text, i)):
        before = text[i - 1] if i else ""
        prefix_ok = not (before.isalnum() or before == "_") or (
            before in "bc" and not (i > 1 and (text[i - 2].isalnum() or text[i - 2] == "_")))
        if prefix_ok:
            close = '"' + m.group(1)
            end = text.find(close, m.end())
            if end < 0:
                raise ValueError("unterminated raw string")
            return end + len(close)
    return None


def _swift_string(text: str, i: int) -> int | None:
    """The end of the string or #/regex/# literal that starts at i, interpolations included, or None."""
    m = SWIFT_OPEN.match(text, i)
    if not m or (m.group(2) == "/" and not m.group(1)):
        return None                                   # a bare /: division or a bare regex, read as code
    hashes, quote = m.group(1), m.group(2)
    close = (quote if quote != "/" else "/") + hashes
    escape = "\\" + hashes
    j = m.end()
    while j < len(text):
        if quote != "/" and text.startswith(escape, j):
            k = j + len(escape)
            j = _swift_interpolation(text, k + 1) if text[k:k + 1] == "(" else k + 1
        elif text.startswith(close, j):
            return j + len(close)
        elif text[j] == "\n" and quote == '"':
            raise ValueError("unterminated string")
        else:
            j += 1
    raise ValueError("unterminated string")


def _swift_interpolation(text: str, j: int) -> int:
    depth = 1
    while j < len(text):
        if (end := _swift_string(text, j)) is not None:
            j = end
            continue
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if not depth:
                return j + 1
        j += 1
    raise ValueError("unterminated interpolation")


def c_family_code(text: str, lang: str) -> str:
    """Rust or Swift source with each comment replaced by a space, except a doc comment (or a run of doc lines of one
    kind, blank lines between) that a tool reads, and a comment a linter or formatter reads: those stay as code. A
    Rust doc comment holding a code block is read (a doc test), so any change in it is code; a Swift one only with a
    compiled snippet (@Snippet, DOC_CODE)."""
    pieces, i, start = [], 0, 0
    literal = _rust_string if lang == "rust" else _swift_string
    while i < len(text):
        if text.startswith("//", i):
            mark, end = _line_doc(text, i, lang), _line_end(text, i)
            while mark:                                    # a doc group: the same marker after only whitespace
                k = end
                while k < len(text) and text[k].isspace():
                    k += 1
                if k >= len(text) or _line_doc(text, k, lang) != mark:
                    break
                end = _line_end(text, k)
        elif text.startswith("/*", i):
            mark, end = _block_doc(text, i), _block_end(text, i)
        else:
            end = literal(text, i)
            if end is None:
                i += 1
                continue
            pieces += [(False, text[start:i]), (True, text[i:end])]
            i = start = end
            continue
        keep = bool(mark) and bool(DOC_CODE[lang].search(text[i:end])) or bool(C_DIRECTIVE.search(text[i:end]))
        pieces += [(False, text[start:i]), (True, text[i:end]) if keep else (False, " ")]
        i = start = end
    pieces.append((False, text[start:]))
    return _squash(pieces)


def toml_code(text: str) -> str:
    """TOML with each # comment replaced by a space; strings verbatim."""
    pieces, i, start = [], 0, 0
    while i < len(text):
        c = text[i]
        if c == "#":
            end = _line_end(text, i)
            pieces += [(False, text[start:i]), (False, " ")]
            i = start = end
            continue
        if c in "\"'":
            triple = text.startswith(c * 3, i)
            close = c * 3 if triple else c
            j = i + len(close)
            while True:
                if j >= len(text) or (not triple and text[j] == "\n"):
                    raise ValueError("unterminated string")
                if c == '"' and text[j] == "\\":
                    j += 2
                elif text.startswith(close, j):
                    j += len(close)
                    while triple and j < len(text) and text[j] == c:
                        j += 1                             # up to two quotes may end the string's own text
                    break
                else:
                    j += 1
            pieces += [(False, text[start:i]), (True, text[i:j])]
            i = start = j
            continue
        i += 1
    pieces.append((False, text[start:]))
    return _squash(pieces)


COMMENT_RULES: dict[str, Callable[[str], str]] = {
    ".py": python_code, ".pyi": python_code, ".toml": toml_code,
    ".rs": lambda text: c_family_code(text, "rust"), ".swift": lambda text: c_family_code(text, "swift")}


def code_text(path: str, text: str) -> str | None:
    """The file's text with its comments out, by its language; None when there is no rule for it or the text does not
    read as that language (such a file is never comment-only: it counts as code)."""
    rule = COMMENT_RULES.get(Path(path).suffix)
    if rule is None:
        return None
    try:
        return rule(text)
    except (ValueError, SyntaxError, tokenize.TokenError, IndexError):
        return None


def _blob(tree, sha: str) -> str | None:
    r = subprocess.run(["git", "-C", str(tree), "cat-file", "blob", sha], capture_output=True)
    if r.returncode:
        return None
    try:
        return r.stdout.decode()
    except UnicodeDecodeError:
        return None


def _comment_change(tree, meta: str, path: str) -> bool:
    """A raw diff row of a modified file, mode unchanged, in a language with a rule whose text without comments is
    the same on both sides."""
    old_mode, new_mode, old_sha, new_sha, status = meta[1:].split()
    if status != "M" or old_mode != new_mode:
        return False
    old, new = _blob(tree, old_sha), _blob(tree, new_sha)
    if old is None or new is None:
        return False
    text = code_text(path, old)
    return text is not None and text == code_text(path, new)


def diff_code_files(tree, base: str, head: str, doc_suffixes: Iterable[str]) -> tuple[list[str], list[str]] | None:
    """The files changed from base to head (commits or trees; merges included) and, among them, the code: every file
    that is neither a document nor a comment-only change (_comment_change). An added, deleted or renamed code file, or
    one the rule cannot read, is code (D412). None when git's raw diff fails."""
    raw = git(tree, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", base, head, check=False)
    if raw.returncode:
        return None
    fields = (getattr(raw, "stdout", "") or "").split("\0")
    rows = [(meta, path) for meta, path in zip(fields[0::2], fields[1::2]) if meta.startswith(":")]
    docs = tuple(doc_suffixes)
    return ([path for _, path in rows],
            [path for meta, path in rows if not path.endswith(docs) and not _comment_change(tree, meta, path)])


def _hunk_lines(diff: str) -> tuple[list[str], list[str]]:
    """The added and removed lines of a `git diff -U0` of one file, without their +/- and without the file headers."""
    lines = diff.splitlines()
    body = lines[next((i for i, line in enumerate(lines) if line.startswith("@@")), len(lines)):]
    return [line[1:] for line in body if line[:1] == "+"], [line[1:] for line in body if line[:1] == "-"]


def diff_test_moves(tree, base: str, head: str, code: list[str],
                    globs: Iterable[str]) -> tuple[list[dict], list[str]] | None:
    """test_moves from base to head (commits or trees), read with exact renames only (-M100%): the test moves, and
    `code` (diff_code_files' code for the same delta) without the moves into integration or validation (D576). None
    when git's raw diff fails; a file whose own diff fails has no changed lines, so it is no move."""
    raw = git(tree, "diff", "--raw", "-z", "-M100%", "--no-abbrev", base, head, check=False)
    if raw.returncode:
        return None
    return test_moves(raw.stdout, lambda path: _hunk_lines(
        git(tree, "diff", "-U0", base, head, "--", path, check=False).stdout), code, globs)


def comment_only(tree, base: str, doc_suffixes: Iterable[str], head: str = "HEAD") -> bool:
    """Something changed from base to head (HEAD by default) and none of it is code by diff_code_files."""
    found = diff_code_files(tree, base, head, doc_suffixes)
    return found is not None and bool(found[0]) and not found[1]


def no_build_kind(team: Team, rec: dict, files: list[str]) -> str | None:
    """'docs-only' (documents only, or no file: a Doc-Level declaration), 'comment-only', 'test-move' (moves_kind,
    D576), or None: a normal landing."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    if not files or docs_only(files, docs):
        return "docs-only"
    try:
        base = own_base(team, rec["tree"])
        return "comment-only" if comment_only(rec["tree"], base, docs) else moves_kind(team, rec, base, docs)
    except (OSError, UnicodeDecodeError, ValueError):
        return None                                   # unreadable: a normal landing


def moves_kind(team: Team, rec: dict, base: str, docs: tuple[str, ...]) -> str | None:
    """'test-move' when the tree's own delta from base is documents, comment-only changes and at least one test moved
    into integration or validation, with nothing else D412 reads as code (D576); its moves go on
    rec["moved_tests"]. None otherwise, or when git's diff fails."""
    delta = diff_code_files(rec["tree"], base, "HEAD", docs)
    # No code: nothing for a move to set aside. Code with none left was set aside by at least one move.
    found = delta and delta[1] and diff_test_moves(rec["tree"], base, "HEAD", delta[1], team.c("test_globs", []))
    if not found or found[1]:
        return None
    rec["moved_tests"] = found[0]
    return "test-move"


def hang_settings(cfg: dict) -> dict[str, str]:
    return {"CODETEAM_HANG_WINDOW": format(cfg.get("hang_min", 10) * 60, "g"),
            "CODETEAM_HANG_CPU_PCT": format(cfg.get("hang_cpu_pct", 1), "g")}


def units_pass(codes: Iterable[int]) -> bool:
    """Every scheduled unit step needs a passing commit record; no steps need no evidence."""
    return all(code == 0 for code in codes)


def queue_entry(wo: str, tip: str, base: str, zones: Iterable[str], queued: str,
                members: list[tuple[str, str]] | None = None, files: list[str] | None = None) -> dict:
    """files: the files the entry changed, given when it owes Stage 2's integration step, which queue-run runs once
    for every ready entry that owes it ("integration": "owed"; rule 13, D554)."""
    entry = {"wos": [wo], "wo": wo, "tip": tip, "base": base, "zones": sorted(zones),
             "queued": queued, "state": "waiting", "review": "pending"}
    if members is not None and len(members) > 1:
        entry.update(wos=[w for w, _ in members], tips=[[w, t] for w, t in members])
    if files is not None:
        entry.update(integration="owed", files=list(files))
    return entry


def entry_members(entry: dict) -> list[tuple[str, str]]:
    return [(w, t) for w, t in entry["tips"]] if "tips" in entry else [(entry["wo"], entry["tip"])]


def units_to_rerun(zone_dirs: dict[str, list[str]], members: list[tuple[str, list[str]]]) -> list[str]:
    zones = []
    for zone, files in members:
        if zone not in zones and touches_zone(zone_dirs, files, zone):
            zones.append(zone)
    return zones


def merge_chain(old: str, members: list[tuple[str, str]], merge_one) -> tuple[list[tuple[str, str]], list[str], str | None]:
    commits = []
    for wo, tip in members:
        commit, files = merge_one(old, wo, tip)
        if commit is None:
            return [], files, wo
        commits.append((wo, commit))
        old = commit
    return commits, [], None


def landing_message(wo: str, zone: str, log_text: str) -> str:
    return f"{wo} ({zone})\n\n{log_text}\n\nWork-Order: {wo}\nZone: {zone}\n{TRAILER}\n"


def overlapping(zone_dirs: dict[str, list[str]], landings: Iterable[tuple[str, list[str]]],
                zones: Iterable[str], doc_suffixes: Iterable[str]) -> list[str]:
    hits = []
    for wo, files in landings:
        code = [f for f in files if not f.endswith(tuple(doc_suffixes))]
        if wo not in hits and any(touches_zone(zone_dirs, code, z) for z in zones):
            hits.append(wo)
    return hits


def recheck_row(M: str, wo: str, overlapping_wos: Iterable[str], zones: Iterable[str], time: str) -> dict:
    return {"time": time, "M": M, "wo": wo, "overlapping": list(overlapping_wos), "zones": sorted(zones)}


def zone_of_file(team, f):
    for z, dirs in team.zones.items():
        if any(d in (".", "") or f == d or f.startswith(d + "/") for d in dirs):
            return z
    return None


def declared_deps(team) -> dict:
    """{zone: [the zones it names]} for each lane that declares `deps`, a list of zone names (the key v5.5's
    lane_deps reads; an empty list counts). A list naming a zone that does not exist, or not a list of names, maps to
    None, as if nothing were declared."""
    out = {}
    for lane in team.m.get("lanes", []):
        if "glob" in lane or "deps" not in lane:
            continue
        name = lane.get("name") or os.path.basename(lane.get("path", ".").strip("/") or ".")
        deps = lane["deps"]
        ok = isinstance(deps, list) and all(isinstance(d, str) and d in team.zones for d in deps)
        out[name] = list(deps) if ok else None
    return out


def in_scope(f: str, c: str) -> bool:
    """f is c, under the folder c, or matches the glob c, as the zone guard matches an owned path (lane_walls)."""
    return c in (".", "") or f == c or f.startswith(c + "/") or fnmatch.fnmatchcase(f, c)


def reach(team, tree, files, base: str | None = None):
    """The zones whose tests the change reaches: the zones that hold a changed file, and every zone whose package
    depends on one of them directly by path (Bob, 2026-11-09: change X and B calls X, test X and B, not A, which
    calls B; zone-tool's scope at depth 1). A zone folder with no package manifest has the whole tree as its scope,
    so the zone is reached by every change, unless it holds documents alone (docs_only_suffixes; an owned document
    file, or a folder of nothing else, empty included), which is its own scope (D589), or its lane declares `deps`
    (D422, Orc-Codeteam-jj #4183): then such a folder or owned file is its own scope, an owned glob matches what it
    matches, and the folders of the zones it names join its scope (theirs too, through them, under reach = "chain").
    A test file (is_test_file, plus the team's [land] test_globs) that a zone owns reaches that zone only, the zone
    with the most specific owned entry holding it (owning_zone): its own test target reads it, not every package
    whose scope covers its folder (D491).
    A file in no zone's scope reaches every zone, with two exceptions (D486, unscoped_reach): a document
    (docs_only_suffixes) reaches nothing, as a landing of documents alone runs no tests; a Cargo.lock reaches the
    zones holding the crates it changes since `base`, when that is known. A contract file ([land.contracts]) reaches
    its consumers as well, test file or not. [land] reach = "chain" follows every package through the dependency
    chain."""
    zt = zone_tool()
    root = Path(tree)
    depth = None if team.c("reach", "direct") == "chain" else 1
    declared = declared_deps(team)

    docs = tuple(team.c("docs_only_suffixes", [".md"]))

    def scope(d):
        """A zone folder's scope. Not in this tree: nothing to test. No manifest at the folder but packages one
        folder down (a Rust-only lib's rust/, an app's rust-bench/ and swift-bench/): the folder and each of
        those packages' scopes. No manifest at all: the entry itself when it is a document file or a folder of
        documents alone (never the tree root), else the whole tree."""
        p = root / d
        if d not in (".", "") and not p.exists():
            return []
        sc = zt.scope_dirs(root, d, depth=depth)
        if sc is not None:
            return sc
        kids = sorted(c.name for c in p.iterdir() if c.is_dir() and ((c / "Package.swift").exists()
                                                                     or (c / "Cargo.toml").exists())) \
            if d not in (".", "") and p.is_dir() else []
        if not kids:
            return documents_only(d, p, docs, Path.is_file, os.walk)
        return [d] + [x for k in kids for x in (zt.scope_dirs(root, f"{d}/{k}", depth=depth) or [])]
    def deps_of(z):
        """The zones z names; under reach = "chain" also the zones they name, and so on."""
        seen, todo = [], list(declared.get(z) or [])
        while todo:
            d = todo.pop(0)
            if d != z and d not in seen:
                seen.append(d)
                todo += (declared.get(d) or []) if depth is None else []
        return seen

    def closure(z, dirs):
        if declared.get(z) is None:          # no deps declared: the package rule alone
            return [s.split("!")[0] for d in dirs for s in scope(d)]
        own = []
        for d in dirs:
            if any(ch in d for ch in "*?["):
                own.append(d)
                continue
            sc = scope(d)
            own += [d] if sc == ["."] else [s.split("!")[0] for s in sc]
        return own + [x for dep in deps_of(z) for x in team.zones[dep]]
    closures = {z: closure(z, dirs) for z, dirs in team.zones.items()}
    hit = set()
    # Contract files (spec v5 §4): a schema, file format, config key or wire protocol listed in [land.contracts] with
    # its consumers; a diff touching one runs every consumer's tests, whatever the path reach finds.
    for pat, consumers in (team.cfg.get("contracts") or {}).items():
        if any(f == pat or fnmatch.fnmatch(f, pat) for f in files):
            hit.update(z for z in consumers if z in team.zones)
    def owners(f):
        return {z for z, cl in closures.items() if any(in_scope(f, c) for c in cl)}
    test_globs = team.c("test_globs", [])
    for f in files:
        owner = owning_zone(team.zones, f, in_scope) if is_test_file(f, test_globs) else None
        if owner is not None:
            hit.add(owner)
            continue
        found = owners(f) or unscoped_reach(tree, f, base, docs, owners)
        if found is None:
            return sorted(filter(closures.get, closures))    # not a zone with nothing in this tree
        hit |= found
    return sorted(hit)
