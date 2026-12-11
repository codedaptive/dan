# comment_rules: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

COMMENT_RULES: dict[str, Callable[[str], str]] = {
    ".py": python_code, ".pyi": python_code, ".toml": toml_code,
    ".rs": lambda text: c_family_code(text, "rust"), ".swift": lambda text: c_family_code(text, "swift")}
