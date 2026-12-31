"""Run an isolated example using text fixtures only."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

runner = Path(__file__).resolve().parents[1] / "inventory.py"
with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    source = base / "models"
    for name, content in {
        "series_a/blank/sample.mph": "alpha",
        "series_a/sample_finished.mph": "demo result",
        "series_b/blank/sample.mph": "bravo",
        "copy/renamed.mph": "alpha",
        "series_c/blank/trial.mph": "charlie",
        "series_c/trial_finished.mph": "",
        "notes.txt": "synthetic example",
    }.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    out = base / "reports"
    subprocess.run([sys.executable, str(runner), str(source), "--out", str(out), "--hash"],
                   check=True, stdout=subprocess.PIPE)
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    print("COMSOL model inventory   /   synthetic demo")
    print(f"{summary['files']} files   {summary['models']} models   {summary['issues']} scan issues")
    for name in ("pairs.csv", "matching_hashes.csv"):
        print("\n" + name)
        for line in (out / name).read_text(encoding="utf-8-sig").splitlines()[1:]:
            fields = line.split(",")
            print(f"{fields[0]:34} {fields[-1][:12]}")
