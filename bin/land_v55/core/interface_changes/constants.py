# constants: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Three constants in one file: CG and CCTING are read outside this folder.

# ---------------------------------------------------------------- interface changes (A1)

CG = os.environ.get("CODETEAM_CODEGRAPH") or "codegraph"   # the CodeGraph CLI (a test sets a stand-in)
CCTING = os.environ.get("CODETEAM_CCTING") or "ccting"     # the ccting CLI, read for a .codegraph/tessera.db index
DECL_KINDS = {"function", "method", "struct", "class", "protocol", "trait", "enum", "interface", "type_alias",
              "typealias", "constant", "constructor", "property", "field", "extension", "impl"}
