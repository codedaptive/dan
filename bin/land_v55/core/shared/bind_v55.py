# bind_v55: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# The [land] v55 functions live in bin/land_v55, one per file, with the names of its files in land_files.py. bind runs
# the functions against bin/codeteam-land's namespace, so they read every name there at call time (a patch on the script
# reaches them), and puts the functions and file names there, so main and the shared paths call them by the same names.
_spec = importlib.util.spec_from_file_location("land_v55", HERE / "land_v55" / "__init__.py")
_land_v55 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_land_v55)
globals().update(_land_v55.bind(globals()))
