"""Relocate host paths only; run the unmodified fixed historical script."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

kind, script, proto, output = sys.argv[1:]
script, proto, output = (Path(p).resolve() for p in (script, proto, output))
output.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(proto))
before={n:hashlib.sha256((proto/n).read_bytes()).hexdigest() for n in ("mock.py","atomic_state.py")}
main=runpy.run_path(str(script))["main"]
import mock, atomic_state
assert Path(mock.__file__).resolve().parent == Path(atomic_state.__file__).resolve().parent == proto
settings={
"agy001":{"CE_TARGET":proto,"OUT":output},
"agy002-d05":{"TARGET_DIR":proto,"SUITE_OUT":output},
"agy002-p03":{"TARGET_DIR":proto,"D09_OUT":output},
}
main.__globals__.update(settings[kind])
if kind=="agy001": (output/"D04-D07-counterexamples").mkdir()
main()
assert before=={n:hashlib.sha256((proto/n).read_bytes()).hexdigest() for n in before}
