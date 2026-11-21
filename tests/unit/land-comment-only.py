#!/opt/homebrew/bin/python3 -u
"""Comment-only work orders (D412, creator #4152, Bob 2026-11-13): code_text takes the comments out of a file by its
language, and two versions with the same result differ only in comments. What a tool reads stays code: Rust doc
comments that hold a code block, Swift doc comments with a compiled snippet (D529), Python docstrings and directive
comments. Pure functions, no git."""
import importlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

setup = importlib.import_module("land-v55-setup")

os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

cl = setup.load_entry("cl_comment_only", run={"stdout": "", "stderr": "", "returncode": 0})
cl.v54_unmoved = Mock(return_value=False)


class Same(unittest.TestCase):
    """same(path, a, b): True when a and b differ only in comments; None when the file has no rule or cannot be read."""

    def same(self, path, a, b):
        x, y = cl.code_text(path, a), cl.code_text(path, b)
        return None if x is None or y is None else x == y

    def comment(self, path, a, b):
        self.assertIs(self.same(path, a, b), True, (cl.code_text(path, a), cl.code_text(path, b)))

    def code(self, path, a, b):
        self.assertIsNot(self.same(path, a, b), True, (cl.code_text(path, a), cl.code_text(path, b)))


class Rust(Same):
    def rust_code_text(self):
        doc = "/// Reads.\n///\n/// ```\n/// let x = read(); // one\n/// ```\npub fn read() {}\n"
        prose = "/// Reads.\n///\n/// ```\n/// read();\n/// ```\npub fn read() {}\n"
        split = "/// ```\n\n/// let x = 1;\n/// ```\npub fn read() {}\n"
        cases = [
            ("line_comment", True, "fn f() {} // one\n", "fn f() {} // two\n"),
            ("added_lines", True, "fn f() {\n    let x = 1;\n}\n", "// header\nfn f() {\n    // why\n    let x = 1;\n}\n"),
            ("nested_block", True, "fn f() { /* a /* b */ c */ g(); }\n", "fn f() { /* changed /* inner */ too */ g(); }\n"),
            ("doc_no_block", True, "/// Reads a row.\npub fn read() {}\n", "/// Reads one row, or none.\npub fn read() {}\n"),
            ("inner_doc_no_block", True, "//! The crate.\nfn f() {}\n", "//! The crate, said better.\nfn f() {}\n"),
            ("doctest_comment", False, doc, doc.replace("// one", "// two")),
            ("doctest_prose", False, prose, prose.replace("Reads.", "Reads a row.")),
            ("split_doc_block", False, split, split.replace("x = 1", "x = 2")),
            ("new_doctest", False, "/// Reads.\npub fn read() {}\n", "/// Reads.\n/// ```\n/// read();\n/// ```\npub fn read() {}\n"),
            ("tilde_fence", False, "//! ~~~\n//! a();\n//! ~~~\n", "//! ~~~\n//! b();\n//! ~~~\n"),
            ("indented_doc", False, "/// Text.\n///\n///     a();\nfn f() {}\n", "/// Text.\n///\n///     b();\nfn f() {}\n"),
            ("block_doc", False, "/** ```\n a();\n``` */\nfn f() {}\n", "/** ```\n b();\n``` */\nfn f() {}\n"),
            ("four_slashes", True, "//// ```\n//// a\nfn f() {}\n", "//// ```\n//// b\nfn f() {}\n"),
            ("plain_block", True, "/*** ``` a */ fn f() {}\n", "/*** ``` b */ fn f() {}\n"),
            ("string_slashes", False, 'let u = "http://a";\n', 'let u = "http://b";\n'),
            ("escaped_quote", False, 'let u = "a \\" // b";\n', 'let u = "a \\" // c";\n'),
            ("raw_string", False, 'let u = r#"say "x" // a"#;\n', 'let u = r#"say "x" // b"#;\n'),
            ("raw_byte_string", False, 'let u = br"// a";\n', 'let u = br"// b";\n'),
            ("char_then_comment", True, "let q = '\"'; // a\nlet r = 1;\n", "let q = '\"'; // b\nlet r = 1;\n"),
            ("char_then_code", False, "let q = '\"'; // a\nlet r = 1;\n", "let q = '\"'; // a\nlet r = 2;\n"),
            ("lifetime_comment", True, "fn f<'a>(x: &'a str) {} // a\n", "fn f<'a>(x: &'a str) {} // b\n"),
            ("lifetime_code", False, "fn f<'a>(x: &'a str) {}\n", "fn f<'b>(x: &'b str) {}\n"),
            ("code_change", False, "fn f() { g(); }\n", "fn f() { h(); }\n"),
        ]
        for row_id, is_comment, before, after in cases:
            with self.subTest(language="rust", row=row_id):
                (self.comment if is_comment else self.code)("a.rs", before, after)
                print(f"PASS rust:{row_id}")
        for row_id, text in [("open_comment", "fn f() {} /* open\n"), ("open_string", 'let s = "open;\n')]:
            with self.subTest(language="rust", row=row_id):
                self.assertIsNone(cl.code_text("a.rs", text))
                print(f"PASS rust:{row_id}")


class Swift(Same):
    def swift_code_text(self):
        # Swift doc blocks are not compiled, but @Snippet directives are (D529).
        doc = "/// Opens.\n///\n/// ```swift\n/// open()\n/// ```\npublic func open() {}\n"
        table = ("/// Three axes pack into the low 20 bits:\n///\n/// ```\n/// bits 0-11   signal_sources_seen\n"
                 "/// bits 12-17  decay_class\n/// ```\n///\n/// more than one source can be set at once (an\n"
                 "/// association seen by both carries both bits).\npublic struct S {}\n")
        snippet = "/// Opens.\n///\n/// @Snippet(path: \"a\")\npublic func open() {}\n"
        interpolation = 'let s = "\\(f("//"))"\nlet x = 1\n'
        regex = "let r = #/http://x/#\nlet y = 1\n"
        cases = [
            ("nested_comment", True, "func f() {} // a\n/* x /* y */ z */\n", "func f() {} // b\n/* p /* q */ r */\n"),
            ("doc_block", True, doc, doc.replace("open()\n///", "open(1)\n///")),
            ("doc_prose", True, doc, doc.replace("Opens.", "Opens the store.")),
            ("doc_no_block", True, "/// Opens.\npublic func open() {}\n", "/// Opens it.\npublic func open() {}\n"),
            ("function_signature", False, doc, doc.replace("open() {}", "open(_ x: Int) {}")),
            ("fenced_table", True, table, table.replace("(an\n/// association seen by both carries both bits)",
                                                        "(a value with both\n/// bits set holds both)")),
            ("snippet_path", False, "/// @Snippet(path: \"a\")\nfunc f() {}\n", "/// @Snippet(path: \"b\")\nfunc f() {}\n"),
            ("snippet_prose", False, snippet, snippet.replace("Opens.", "Opens the store.")),
            ("interpolation_code", False, interpolation, interpolation.replace("x = 1", "x = 2")),
            ("interpolation_comment", True, interpolation, interpolation.replace("let x = 1", "let x = 1 // note")),
            ("multiline_string", False, 'let s = """\n// a\n"""\n', 'let s = """\n// b\n"""\n'),
            ("raw_string", False, 'let s = #"say "x" // a"#\n', 'let s = #"say "x" // b"#\n'),
            ("regex_following_code", False, regex, regex.replace("y = 1", "y = 2")),
            ("regex_content", False, regex, regex.replace("http://x", "http://z")),
            ("swiftlint", False, "// swiftlint:disable all\nfunc f() {}\n", "// swiftlint:disable:next all\nfunc f() {}\n"),
            ("operator_spacing", False, "let x = a - b\n", "let x = a -b\n"),
        ]
        for row_id, is_comment, before, after in cases:
            with self.subTest(language="swift", row=row_id):
                (self.comment if is_comment else self.code)("a.swift", before, after)
                print(f"PASS swift:{row_id}")


class Python(Same):
    def python_code_text(self):
        cases = [
            ("comments", True, "x = 1  # one\n\n# block\ndef f():\n    return x\n",
             "x = 1  # two\n\ndef f():\n    # inside\n    return x\n"),
            ("docstring", False, 'def f():\n    """One."""\n', 'def f():\n    """Two."""\n'),
            ("noqa", False, "import a  # noqa\n", "import a\n"),
            ("type_ignore", False, "x = f()  # type: ignore\n", "x = f()\n"),
            ("type_annotation", False, "x = []  # type: list[int]\n", "x = []  # type: list[str]\n"),
            ("encoding", False, "# -*- coding: utf-8 -*-\nx = 1\n", "# -*- coding: latin-1 -*-\nx = 1\n"),
            ("shebang", False, "#!/usr/bin/env python3\nx = 1\n", "#!/usr/bin/env python3.11\nx = 1\n"),
            ("pragma", False, "x = 1  # pragma: no cover\n", "x = 1\n"),
            ("hash_string", False, 'x = "# a"\n', 'x = "# b"\n'),
            ("indentation", False, "if a:\n    b()\nc()\n", "if a:\n    b()\n    c()\n"),
        ]
        for row_id, is_comment, before, after in cases:
            with self.subTest(language="python", row=row_id):
                (self.comment if is_comment else self.code)("a.py", before, after)
                print(f"PASS python:{row_id}")
        with self.subTest(language="python", row="unreadable"):
            self.assertIsNone(cl.code_text("a.py", 'x = """open\n'))
            print("PASS python:unreadable")


class Toml(Same):
    def toml_code_text(self):
        cases = [
            ("comment", True, '[dependencies]\nserde = "1" # one\n', '# top\n[dependencies]\nserde = "1" # two\n'),
            ("basic_string", False, 'a = "x # one"\n', 'a = "x # two"\n'),
            ("literal_string", False, "a = 'x # one'\n", "a = 'x # two'\n"),
            ("multiline_string", False, 'a = """\n# one\n"""\n', 'a = """\n# two\n"""\n'),
        ]
        for row_id, is_comment, before, after in cases:
            with self.subTest(language="toml", row=row_id):
                (self.comment if is_comment else self.code)("Cargo.toml", before, after)
                print(f"PASS toml:{row_id}")


class CodeText(Rust, Swift, Python, Toml):
    def test_code_text(self):
        self.rust_code_text()
        self.swift_code_text()
        self.python_code_text()
        self.toml_code_text()
        for path in ("run.sh", "a.ts", "a.js", "ci.yaml", "Makefile", "bin/codeteam-land"):
            with self.subTest(row=f"no_rule:{path}"):
                self.assertIsNone(cl.code_text(path, "# a\n"), path)
                print(f"PASS no_rule:{path}")


class Kind(unittest.TestCase):
    """no_build_kind: documents alone are docs-only; otherwise comment_only decides, measured from the tree's own base,
    and a test move with no code left skips the build."""

    def test_no_build_kind(self):
        def move(group, source):
            return {"path": f"tests/{group}/test_x.py", "from": f"tests/{source}/test_x.py",
                    "to": f"tests/{group}/test_x.py", "group": group}
        integration, unit, validation = move("integration", "unit"), move("unit", "integration"), move("validation", "unit")
        rows = [
            ("documents", ["a.md"], None, None, "docs-only"),
            ("no_files", [], None, None, "docs-only"),
            ("comments", ["a.rs", "a.md"], True, None, "comment-only"),
            ("code", ["a.rs"], False, None, None),
            ("integration_move", [integration["path"]], False, ([integration], []), "test-move"),
            ("unit_move_code_left", [unit["path"]], False, ([unit], [unit["path"]]), None),
            ("validation_move", [validation["path"]], False, ([validation], []), "test-move"),
            ("git_failure", ["a.rs"], OSError(), None, None),
        ]
        team = Mock()
        team.c.side_effect = lambda key, default: default
        for row_id, files, comment, moves, expected in rows:
            rec = {"tree": "/t"}
            failure = comment if isinstance(comment, Exception) else None
            with self.subTest(row=row_id), patch.object(cl, "diff_test_moves", return_value=moves, create=True), \
                    patch.object(cl, "diff_code_files", return_value=(["a.rs"], ["a.rs"])), \
                    patch.object(cl, "own_base", return_value="B"), \
                    patch.object(cl, "comment_only", return_value=comment, side_effect=failure) as asked:
                self.assertEqual(cl.no_build_kind(team, rec, files), expected)
                if comment is None:
                    asked.assert_not_called()
                else:
                    asked.assert_called_once_with("/t", "B", (".md",))
                if expected == "test-move":
                    self.assertEqual(rec["moved_tests"], moves[0])


class CommentOnlyDiff(unittest.TestCase):
    """comment_only reads git's raw diff from base to HEAD: an added, deleted or mode-changed code file is code."""

    def test_comment_only(self):
        same = {"aa": "fn f() {}\n", "bb": "fn f() {}\n"}
        rows = [
            ("comment_changed", True, [(":100644 100644 aa bb M", "src/a.rs"), (":100644 100644 cc dd M", "README.md")],
             {"aa": "fn f() {} // a\n", "bb": "fn f() {} // b\n"}),
            ("added", False, [(":000000 100644 00 bb A", "src/new.rs")], same),
            ("deleted", False, [(":100644 000000 aa 00 D", "src/old.rs")], same),
            ("mode_changed", False, [(":100644 100755 aa bb M", "src/a.rs")], same),
            ("no_rule", False, [(":100644 100644 aa bb M", "run.sh")], {"aa": "# a\n", "bb": "# b\n"}),
            ("no_text", False, [(":100644 100644 aa bb M", "a.rs")], {"aa": None, "bb": "x"}),
            ("nothing_changed", False, [], {}),
        ]
        for row_id, expected, diff, blobs in rows:
            raw = SimpleNamespace(returncode=0, stdout="".join(f"{meta}\0{path}\0" for meta, path in diff), stderr="")
            with self.subTest(row=row_id), patch.object(cl, "git", return_value=raw) as git, \
                    patch.object(cl, "_blob", side_effect=lambda tree, sha: blobs.get(sha)):
                self.assertIs(cl.comment_only("/t", "B", (".md",)), expected)
                git.assert_called_once_with("/t", "diff", "--raw", "-z", "--no-renames", "--no-abbrev", "B", "HEAD",
                                            check=False)


class Records(unittest.TestCase):
    """The landing row says 'comment-only: no build, no tests'; such a landing never triggers another's recheck."""

    def test_intervening_landings_for_a_recheck_skip_comment_only_rows(self):
        # A docs-only row stays: overlapping() drops its documents, so code a merge brought still counts.
        with tempfile.TemporaryDirectory() as tmp:
            team = SimpleNamespace(dir=Path(tmp), repo=Path(tmp))
            rows = [{"hash": "h1", "range": "a..h1", "wos": ["code"]},
                    {"hash": "h2", "range": "h1..h2", "wos": ["comments"], "no_build": "comment-only: no build, no tests"},
                    {"hash": "h3", "range": "h2..h3", "wos": ["docs"], "no_build": "docs-only: no build, no tests"}]
            (Path(tmp) / "landed.log").write_text("".join(json.dumps(r) + "\n" for r in rows))
            # Neither landing is in the base; both are in landing.
            git = lambda cwd, *args, check=True: SimpleNamespace(returncode=1 if args[-1] == "base" else 0, stdout="")
            with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", return_value="A/x.rs"):
                every = cl.intervening_landings(team, "base", "old")
                builds = cl.intervening_landings(team, "base", "old", builds=True)
        self.assertEqual([wo for wo, _ in every], ["code", "comments", "docs"])
        self.assertEqual([wo for wo, _ in builds], ["code", "docs"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
