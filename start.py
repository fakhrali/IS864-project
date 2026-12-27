import os
import subprocess
import sys
import venv
from pathlib import Path

root = Path(__file__).resolve().parent
py = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if sys.version_info[:2] != (3, 12):
    sys.exit("Run this with Python 3.12.")
stage = sys.argv[1]
if stage == "M2":
    if not py.exists():
        print("Creating local Python environment...")
        venv.EnvBuilder(with_pip=True).create(root / ".venv")
    subprocess.run(
        [
            str(py),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-q",
            "-r",
            str(root / "pilot" / "requirements.txt"),
        ],
        check=True,
    )
    subprocess.run([str(py), "-m", "pip", "check"], check=True)
elif stage != "M3":
    sys.exit("Choose M2 or M3.")
script = "benchmark.py" if stage == "M2" else "experiment.py"
sys.exit(subprocess.call([str(py), "-u", str(root / "study" / script)], cwd=root))
