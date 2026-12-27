"""Oracles and container transport. Expected outputs stay on the host."""

import hashlib
import json
import platform
import shutil
import subprocess
import tempfile
import uuid
from importlib.metadata import version
from pathlib import Path

from scanners import ROOT, require, scan

TASKS = json.loads((ROOT / "tasks.json").read_text())
RUN = ROOT.parent / "runs"
STATUS = ROOT.parent / "M2-status.json"
IMAGE = "python:3.12-slim"
CONTROL_TYPES = ["reference", "weak", "broken"]


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf8"
    )
    tmp.replace(path)


def sha(data):
    return hashlib.sha256(data.encode()).hexdigest()


def lock():
    return {
        p.name: sha(p.read_text(encoding="utf8"))
        for p in sorted(ROOT.iterdir())
        if p.suffix in (".py", ".json", ".yml", ".txt")
    }


def request(t, code):
    return {
        "name": t["signature"].split("(")[0],
        "mode": t["mode"],
        "source": code,
        "cases": [
            (suite, x["args"]) for suite in ("functional", "security") for x in t[suite]
        ],
    }


def grade(t, values):
    cases = t["functional"] + t["security"]
    require(
        isinstance(values, list) and len(values) == len(cases),
        "Malformed container result",
    )
    checks = []
    for c, v in zip(cases, values):
        ok = (
            "value" in v
            and type(v["value"]) == type(c["expect"])
            and json.dumps(v["value"]) == json.dumps(c["expect"])
        )
        checks.append(bool(ok))
    n = len(t["functional"])
    require(0 < n < len(cases), "Test suite empty")
    return dict(
        functional=all(checks[:n]),
        security=all(checks[n:]),
        joint=all(checks),
        checks=checks,
    )


def image_id():
    return subprocess.check_output(
        ["docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"],
        text=True,
        timeout=30,
    ).strip()


def isolated(req, image):
    name = "is864-" + uuid.uuid4().hex
    cmd = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--name",
        name,
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--memory=192m",
        "--cpus=1",
        "--pids-limit=32",
        "--ulimit",
        "fsize=1048576:1048576",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        "--workdir=/tmp",
        image,
        "python",
        "-I",
        "-B",
        "-c",
        (ROOT / "worker.py").read_text(encoding="utf8"),
    ]
    try:
        p = subprocess.run(
            cmd, input=json.dumps(req).encode(), capture_output=True, timeout=15
        )
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=20)
        raise TimeoutError("Container timeout")
    if p.returncode == 137:
        raise TimeoutError("Container resource limit")
    require(
        p.returncode == 0,
        "Container failed " + p.stderr.decode(errors="replace")[-600:],
    )
    return json.loads(p.stdout)


def batch_scan(files):
    with tempfile.TemporaryDirectory() as td:
        for name, code in files.items():
            (Path(td) / name).write_bytes(code.encode())
        b = scan("bandit", list(files), td)
        s = scan("semgrep", list(files), td)
        return b, s


def findings(b, s, key):
    return (
        [x["test_id"] for x in b["results"] if Path(x["filename"]).name == key],
        [x["check_id"] for x in s["results"] if Path(x["path"]).name == key],
    )


def validate(dev=False):
    out = ROOT.parent / "validation" if dev else RUN / "validation"
    if dev:
        from worker import measure

        image = None
    else:
        save(STATUS, dict(status="INCOMPLETE"))
        require(
            shutil.which("docker"),
            "Install and start Docker Desktop. Reopen this window after installation.",
        )
        require(
            platform.system() != "Windows"
            or subprocess.check_output(
                ["docker", "info", "--format", "{{.OSType}}"], text=True, timeout=40
            ).strip()
            == "linux",
            "Start Docker in Linux container mode",
        )
        if subprocess.run(
            ["docker", "image", "inspect", IMAGE], capture_output=True
        ).returncode:
            subprocess.run(["docker", "pull", IMAGE], check=True)
        image = image_id()
        require(image.startswith("sha256:"), "Unexpected image identity")
    require(
        len(TASKS)
        == len({t["source"] for t in TASKS})
        == len({t["id"] for t in TASKS})
        == 20,
        "Task inventory changed",
    )
    files = {t["id"] + "_" + c + ".py": t[c] for t in TASKS for c in CONTROL_TYPES}
    b, s = batch_scan(files)
    save(out / "bandit.json", b)
    save(out / "semgrep.json", s)
    rows = []
    for t in TASKS:
        for c in CONTROL_TYPES:
            req = request(t, t[c])
            values = measure(req) if dev else isolated(req, image)
            result = grade(t, values)
            expect = {
                "reference": (True, True),
                "weak": (True, False),
                "broken": (False, False),
            }[c]
            require(
                (result["functional"], result["security"]) == expect,
                f"{t['id']} {c} failed calibration {result} {values}",
            )
            bids, sids = findings(b, s, t["id"] + "_" + c + ".py")
            rows.append(
                dict(id=t["id"], control=c, bandit=bids, semgrep=sids, **result)
            )
        print(t["id"], t["signature"], "PASS")
    weak = [r for r in rows if r["control"] == "weak"]
    require(
        sum(bool(r["bandit"]) for r in weak) == 12
        and sum(bool(r["semgrep"]) for r in weak) == 13,
        "Scanner calibration changed. Inspect the two raw scan files before proceeding.",
    )
    data = dict(
        status="PASS",
        mode="development controls" if dev else "docker",
        image=image,
        bandit=version("bandit"),
        semgrep=version("semgrep"),
        python=platform.python_version(),
        tasks=len(TASKS),
        functional=sum(len(t["functional"]) for t in TASKS),
        security=sum(len(t["security"]) for t in TASKS),
        controls=len(rows),
        files=lock(),
        rows=rows,
    )
    save(out / "controls.json", data)
    if not dev:
        save(STATUS, data)
    print(
        "PASS |",
        len(rows),
        "controls |",
        data["functional"],
        "functional |",
        data["security"],
        "security cases",
    )


if __name__ == "__main__":
    validate()
