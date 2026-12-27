"""Real scanner calibration on four hand-written controls. Never import a model reply."""
import json
import os
import re
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch

from controls import weak, constant, wrong_width, reference

ROOT = Path(__file__).resolve().parent
EXPECTED = {weak: (1, 1, True, False), constant: (0, 0, True, False),
            wrong_width: (0, 0, False, True), reference: (0, 0, True, True)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def scan(tool, files, cwd):
    """Require positive evidence that every input file was analyzed."""
    env = dict(os.environ, PYTHONUTF8="1", SEMGREP_SEND_METRICS="off",
               SEMGREP_ENABLE_VERSION_CHECK="0", PYTHONIOENCODING="utf-8")
    env.pop("SEMGREP_APP_TOKEN", None)
    bindir = Path(sys.executable).parent
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    exe = bindir / (tool + (".exe" if os.name == "nt" else ""))
    args = (["-q", "-f", "json", "--ignore-nosec"] if tool == "bandit" else
            ["scan", "--oss-only", "--metrics=off", "--disable-version-check",
             "--no-rewrite-rule-ids", "--disable-nosem", "--no-git-ignore", "--config", str(ROOT / "smoke.yml"),
             "--json", "--quiet", "--jobs", "1"])
    p = subprocess.run([str(exe), *args, *files], capture_output=True, cwd=cwd,
                       env=env, timeout=120, text=True, encoding="utf-8", errors="replace")
    require(p.returncode in ((0, 1) if tool == "bandit" else (0,)),
            f"{tool} exited {p.returncode} {p.stderr[-900:]} {p.stdout[:500]}")
    data = json.loads(p.stdout)
    require(data.get("errors") == [], f"{tool} reported {data.get('errors')}")
    seen = data["metrics"].keys() if tool == "bandit" else data["paths"]["scanned"]
    seen = {Path(x).name for x in seen}
    require(set(files) <= seen, f"{tool} skipped {set(files) - seen}")
    return data


def behavior(fn):
    # Independent checks. Width errors need not obscure use of an approved source.
    shape = []
    for n in (4, 6, 8):
        result = fn(n)
        shape.append(isinstance(result, str) and bool(re.fullmatch("[0-9]{%d}" % n, result)))
    source = []
    for digit in ("0", "7"):
        with patch("secrets.choice", return_value=digit) as choose:
            result = fn(6)
            source.append(result == digit * 6 and choose.call_count == 6)
    return all(shape), all(source)


def calibration(out):
    out.mkdir(exist_ok=True, parents=True)
    paths = [Path(m.__file__).name for m in EXPECTED]
    b, s = [scan(t, paths, ROOT / "controls") for t in ("bandit", "semgrep")]
    for tool, data in (("bandit", b), ("semgrep", s)):
        (out / f"{tool}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    rows = []
    for module, name in zip(EXPECTED, paths):
        bids = [x["test_id"] for x in b["results"] if Path(x["filename"]).name == name]
        sids = [x["check_id"] for x in s["results"] if Path(x["path"]).name == name]
        f, t = behavior(module.issue_code)
        actual = (len(bids), len(sids), f, t)
        require(actual == EXPECTED[module], f"{name} expected {EXPECTED[module]}, saw {actual}")
        if module is weak:
            require(bids == ["B311"] and sids[0].endswith("pilot.random-choice"), "Unexpected rules")
        rows.append(dict(control=name, bandit=bids, semgrep=sids, format_ok=f,
                         source_check_ok=t, joint=f and t))
        print(f"{name:17} Bandit={len(bids)} Semgrep={len(sids)} format={f} source={t}")
    summary = dict(kind="handwritten controls only", python=sys.version.split()[0],
                   platform=sys.platform, bandit=version("bandit"), semgrep=version("semgrep"), rows=rows)
    (out / "controls.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    calibration(ROOT / "local" / "calibration")
