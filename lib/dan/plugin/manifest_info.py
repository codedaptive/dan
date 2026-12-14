def manifest_info(ports, manifest):
    m = ports.files.read_manifest(manifest)
    return m.get("product", ""), m.get("v2", {}).get("herdr_session", "codeteam")
