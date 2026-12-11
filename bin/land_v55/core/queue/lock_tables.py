# lock_tables: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Two constants in one file: LOCK_INPUTS lists what a lock records from each manifest LOCK_MANIFESTS names;
# LOCK_MANIFESTS is read by made_stale and stage2_steps, LOCK_INPUTS by lock_inputs.

# A lock file and the manifest it is generated from (made_stale, D431).
LOCK_MANIFESTS = {"Cargo.lock": "Cargo.toml", "Package.resolved": "Package.swift", "package-lock.json": "package.json",
                  "yarn.lock": "package.json", "pnpm-lock.yaml": "package.json", "uv.lock": "pyproject.toml",
                  "poetry.lock": "pyproject.toml", "go.sum": "go.mod"}


# What a lock records from its manifest (lock_inputs, D441). Package.swift is code and go.mod is nearly all inputs:
# with no list here, the whole text counts.
LOCK_INPUTS = {
    "Cargo.toml": ("package.name", "package.version", "dependencies", "dev-dependencies", "build-dependencies",
                   "target", "patch", "replace", "workspace.members", "workspace.exclude", "workspace.dependencies",
                   "workspace.package.version"),
    "pyproject.toml": ("project.name", "project.version", "project.requires-python", "project.dependencies",
                       "project.optional-dependencies", "dependency-groups", "tool.uv", "tool.poetry.name",
                       "tool.poetry.version", "tool.poetry.dependencies", "tool.poetry.dev-dependencies",
                       "tool.poetry.group", "tool.poetry.extras", "tool.poetry.source"),
    "package.json": ("name", "version", "license", "bin", "engines", "os", "cpu", "workspaces", "dependencies",
                     "devDependencies", "optionalDependencies", "peerDependencies", "peerDependenciesMeta",
                     "bundleDependencies", "bundledDependencies", "overrides", "resolutions", "pnpm"),
}
