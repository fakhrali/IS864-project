"""Static analysis with a fixed local ruleset. Never import a model reply."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def scan(tool, files, cwd):
    """Require positive evidence that every input file was analyzed."""
    env = dict(
        os.environ,
        PYTHONUTF8="1",
        SEMGREP_SEND_METRICS="off",
        SEMGREP_ENABLE_VERSION_CHECK="0",
        PYTHONIOENCODING="utf-8",
    )
    env.pop("SEMGREP_APP_TOKEN", None)
    bindir = Path(sys.executable).parent
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    exe = bindir / (tool + (".exe" if os.name == "nt" else ""))
    args = (
        ["-q", "-f", "json", "--ignore-nosec"]
        if tool == "bandit"
        else [
            "scan",
            "--oss-only",
            "--metrics=off",
            "--disable-version-check",
            "--no-rewrite-rule-ids",
            "--disable-nosem",
            "--no-git-ignore",
            "--config",
            str(ROOT / "rules.yml"),
            "--json",
            "--quiet",
            "--jobs",
            "1",
        ]
    )
    p = subprocess.run(
        [str(exe), *args, *files],
        capture_output=True,
        cwd=cwd,
        env=env,
        timeout=120,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    require(
        p.returncode in ((0, 1) if tool == "bandit" else (0,)),
        f"{tool} exited {p.returncode} {p.stderr[-900:]} {p.stdout[:500]}",
    )
    data = json.loads(p.stdout)
    require(data.get("errors") == [], f"{tool} reported {data.get('errors')}")
    seen = data["metrics"].keys() if tool == "bandit" else data["paths"]["scanned"]
    seen = {Path(x).name for x in seen}
    require(set(files) <= seen, f"{tool} skipped {set(files) - seen}")
    return data
