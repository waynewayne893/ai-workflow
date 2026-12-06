"""Run the unmodified fixed AGY source with only its host paths relocated."""
from pathlib import Path
import runpy
import sys

source, candidate, output = (Path(arg).resolve() for arg in sys.argv[1:])
sys.path.insert(0, str(candidate))
main = runpy.run_path(str(source))["main"]
main.__globals__.update(CE_TARGET=candidate, OUT=output)
(output / "D04-D07-counterexamples").mkdir(parents=True, exist_ok=True)
main()
