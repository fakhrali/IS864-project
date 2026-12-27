"""IS-864 M1. Run from an extracted folder with Python 3.12."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args):
    subprocess.run([str(PY), *args], cwd=ROOT, check=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--setup", action="store_true", help="Install dependencies and download missing models")
    cli.add_argument("--controls", action="store_true", help="Only validate the scanners and hand-written controls")
    args = cli.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("Use Python 3.12. On Windows try py -3.12 start.py --setup")
    if args.setup:
        if not PY.exists():
            print("Creating the project environment...", flush=True)
            venv.EnvBuilder(with_pip=True).create(ENV)
        print("Installing Bandit and Semgrep in .venv...", flush=True)
        run("-m", "pip", "install", "--disable-pip-version-check", "--quiet", "-r", "requirements.txt")
        run("-m", "pip", "check")
    if not PY.exists():
        raise RuntimeError("Run with --setup first.")
    opts = ["--pull"] if args.setup else []
    run("-u", "checks.py" if args.controls else "pilot.py", *([] if args.controls else opts))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as err:
        print(f"STOPPED | {err}")
        sys.exit(1)
