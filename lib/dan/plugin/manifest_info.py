from dan.paths.new_stored_names import NEW_STORED


def manifest_info(ports, manifest):
    m = ports.files.read_manifest(manifest)
    return m.get("product", ""), m.get("v2", {}).get("herdr_session", NEW_STORED.session)
