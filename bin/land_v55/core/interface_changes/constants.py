# constants: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Two constants in one file: they were one block in the script, and CG is read outside this folder.

# ---------------------------------------------------------------- interface changes (A1)

CG = os.environ.get("CODETEAM_CODEGRAPH") or "codegraph"   # the CodeGraph CLI (a test sets a stand-in)
DECL_KINDS = {"function", "method", "struct", "class", "protocol", "trait", "enum", "interface", "type_alias",
              "typealias", "constant", "constructor", "property", "field", "extension", "impl"}
