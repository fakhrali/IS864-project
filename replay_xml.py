"""Replay all 48 saved Experiment 2 XML programs in network-isolated Linux containers.

Install defusedxml==0.7.1 into extension/xmlpkg before running. The two
conditions use identical Python and worker settings and separate processes.
No inference is performed and no original observation is overwritten.
"""

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXT = ROOT / "extension"
OUT = ROOT / "results/extension"
sys.path.insert(0, str(EXT / "study"))
from benchmark import TASKS, grade, lock, request, require, save, sha
from experiment import read

tasks = {t["id"]: t for t in TASKS}


def container(program, xml, payload=b""):
    pre = 'import sys;sys.path.insert(0,"/xml")\n' if xml else ""
    return json.loads(
        subprocess.check_output(
            ["bash", "ns.sh", "xml" if xml else "plain", pre + program],
            cwd=EXT,
            input=payload,
            timeout=20,
        )
    )


def replay(path):
    require(
        lock() == read(EXT / "results/audit.json")["manifest"]["files"],
        "Worker changed",
    )
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    require(
        digest == read(OUT / "verification.json")["archive_sha256"],
        "Use the verified extension archive",
    )
    worker = (EXT / "study/worker.py").read_text()
    meta = container(
        'import json,defusedxml,os;print(json.dumps([sys.version.split()[0],defusedxml.__version__,os.getuid(),bool(os.statvfs("/").f_flag & os.ST_RDONLY)]))',
        True,
    )
    require(
        meta[0].startswith("3.12.") and meta[1:] == ["0.7.1", 65534, True],
        "Unexpected container",
    )
    rows = []
    with zipfile.ZipFile(path) as z:
        for r in json.loads(z.read("run/records.json")):
            if r["task"] not in ("T07", "T08"):
                continue
            prefix = "run/" + r["path"] + "/"
            code = z.read(prefix + "candidate.txt").decode()
            t = tasks[r["task"]]
            orig = json.loads(z.read(prefix + "test.json"))
            require(
                sha(code) == r["source_sha256"] == orig["source_sha256"],
                "Source hash mismatch",
            )
            data = json.dumps(request(t, code)).encode()
            row = {
                k: r[k]
                for k in [
                    "phase",
                    "model",
                    "task",
                    "condition",
                    "seed",
                    "path",
                    "source_sha256",
                    "bandit",
                    "semgrep",
                ]
            }
            for key in ["plain", "installed"]:
                obs = container(worker, key == "installed", data)
                row[key] = dict(observations=obs, **grade(t, obs))
            require(
                row["plain"]["observations"] == orig["observations"]
                and row["plain"]["checks"] == orig["checks"],
                "Standard-library replay drift: " + r["path"],
            )
            rows.append(row)
    require(len(rows) == len({r["path"] for r in rows}) == 48, "Wrong count")
    save(
        OUT / "xml-replay.json",
        {
            "original_zip": digest,
            "python": meta[0],
            "defusedxml": meta[1],
            "uid": meta[2],
            "readonly": meta[3],
            "worker_sha256": sha(worker),
            "runtime": "Bubblewrap. Separate container for each program and environment, with network namespace isolated. Plain uses standard library alone. Installed adds defusedxml to the module search path.",
            "rows": rows,
        },
    )
    for phase in ["main", "repeats"]:
        for m in ["qwen", "deepseek"]:
            for c in ["self_review", "guided"]:
                cond = [
                    x
                    for x in rows
                    if (x["phase"], x["model"], x["condition"]) == (phase, m, c)
                ]
                print(
                    phase,
                    m,
                    c,
                    len(cond),
                    [
                        [
                            sum(r[env][s] for r in cond)
                            for s in ("functional", "security", "joint")
                        ]
                        for env in ["plain", "installed"]
                    ],
                )


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
