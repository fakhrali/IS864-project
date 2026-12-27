"""Bootstrap the same scanner versions as the first experiment."""

import os
import subprocess
import sys
import venv
from pathlib import Path

folder = Path(__file__).resolve().parent
if sys.version_info[:2] != (3, 12):
    sys.exit("Please use Python 3.12.")
os.chdir(folder)
python = folder / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not python.exists():
    print("Creating the local scanner environment...")
    venv.EnvBuilder(with_pip=True).create(folder / ".venv")
if not (folder / ".venv" / ".installed").exists():
    subprocess.run(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            "pilot/requirements.txt",
        ],
        check=True,
    )
    subprocess.run([str(python), "-m", "pip", "check"], check=True)
    (folder / ".venv" / ".installed").touch()
sys.exit(subprocess.call([str(python), "-u", "extend.py"]))
