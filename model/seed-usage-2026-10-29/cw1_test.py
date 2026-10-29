import json, tempfile, types, importlib.machinery, importlib.util, io, contextlib
from pathlib import Path
spec = importlib.util.spec_from_loader("ct", importlib.machinery.SourceFileLoader("ct", "/Users/bob/devlop/codeteam/bin/codeteam"))
ct = importlib.util.module_from_spec(spec); spec.loader.exec_module(ct)
d = Path(tempfile.mkdtemp())
class T:
    assistants = {}
    general = d / "general.log"
    def inbox(self, n): return d / n
    def cmd(self, v): return f"codeteam {v} M"
t = T(); ct.load_team = lambda t, write=False: {"lanes": {"L": {}}}; ct.own_names = lambda t, n: {"L", "Coord-L"}
box = d / "L"; box.mkdir()
def msg(i, to="L"): (box / f"{i:03}.json").write_text(json.dumps({"chan": "c", "time": "t", "from": "orc", "type": "REQUEST", "to": to, "text": f"m{i}"}))
def run(now):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ct.cmd_watch(t, types.SimpleNamespace(name="L", also=[], timeout=4, now=now))
    return out.getvalue().strip().replace("\n", " / ")
msg(1)
print("1 background:", run(False))
print("2 re-armed  :", run(False))            # must not wake on m1 again: times out
print("3 --now     :", run(True))             # must print m1 and file it
msg(2); msg(3, to="all")
print("4 background:", run(False))            # m2 only
print("5 --now     :", run(True))
print("6 --now     :", run(True))
print("inbox left:", sorted(x.name for x in box.glob('*.json')), "read:", sorted(x.name for x in (box/'read').glob('*.json')))
