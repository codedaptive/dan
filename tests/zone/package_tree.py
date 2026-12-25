import pytest
from dan.model.process import Result


@pytest.fixture
def package_tree(zone_ports):
    p = zone_ports
    root = p.cwd
    p.env = {"ZONE_SCOPE_ALWAYS": "scripts"}
    p.files.ensure_folder(root / ".git")
    files = {
        "Kit/Package.swift": (
            '// swift-tools-version: 5.9\nimport PackageDescription\n'
            'let package = Package(name: "Kit", targets: [.target(name: "Kit"),\n'
            '.testTarget(name: "KitTests", dependencies: ["Kit"], path: "Tests/KitTests"),\n'
            '.testTarget(name: "KitIntegrationTests", dependencies: ["Kit"], '
            'path: "Tests/Integration/KitIntegrationTests")])\n'
        ),
        "Kit/Sources/Kit/kit.swift": "public let kit = 1\n",
        "Kit/Catalog/pyproject.toml": '[project]\nname = "catalog"\nversion = "1.0.0"\n',
        "Kit/Catalog/tests/test_catalog.py": "def test_catalog(): pass\n",
        "Kit/Catalog/catalog.py": "value = 1\n",
    }
    for name, text in files.items():
        p.files.ensure_folder((root / name).parent)
        p.files.write_atomic(root / name, text)
        p.git.working(str(root)).files[name] = text.encode()
    p.git.stage(str(root))
    p.git.commit(str(root), "initial")
    p.proc.programs["sh"] = lambda call: (0, Result(0, (call.argv[-1] + "\n").encode()))
    p.proc.programs["mark"] = lambda call: (0, Result(0))
    return p
