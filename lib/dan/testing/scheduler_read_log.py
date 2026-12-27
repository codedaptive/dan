from pathlib import Path


class ReadLog:
    def __init__(self, files):
        self.files, self.calls, self.paths, self.sizes = files, [], [], []

    def __getattr__(self, name):
        method = getattr(self.files, name)
        if name not in ("read_bytes", "lines", "read_text", "binary_lines"):
            return method

        def read(path, *args, **kwargs):
            self.calls.append((Path(path), name, kwargs.get("offset", 0)))
            self.paths.append(Path(path))
            result = method(path, *args, **kwargs)
            if name == "read_bytes":
                self.sizes.append(len(result))
            return result

        return read
