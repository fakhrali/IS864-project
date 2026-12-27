"""Produce case-level evidence, alerts, literal prompts and sensitivity tables without executing saved programs."""

import csv
import hashlib
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "audit"
sys.path.insert(0, str(ROOT / "extension"))
import analysis as a

sys.path.insert(0, str(ROOT / "study"))
from benchmark import grade, require, sha


def write(filename, rows):
    with (OUT / filename).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load(z, s):
    return json.loads(z.read(s + ".json"))


def audit(first, second):
    OUT.mkdir(exist_ok=True)
    data = a.read(ROOT / "results/extension/xml-replay.json")
    require(
        hashlib.sha256(first.read_bytes()).hexdigest()
        == a.read(ROOT / "results/audit.json")["zip_sha256"],
        "Original ZIP mismatch",
    )
    require(
        hashlib.sha256(second.read_bytes()).hexdigest() == data["original_zip"],
        "Extension ZIP mismatch",
    )
    cases = []
    alerts = []
    requests = []
    scans = []
    batches = {}
    with zipfile.ZipFile(first) as z1, zipfile.ZipFile(second) as z2:
        orig = load(z1, "formal/results")
        ext = load(z2, "run/records")
        for z, rows in [(z1, orig), (z2, ext)]:
            for r in rows:
                m, i, c = r["model"], r["task"], r["condition"]
                phase = r.get("phase", "original")
                p = f"formal/{m}/{i}/{c}" if z == z1 else "run/" + r["path"]
                attrs = {
                    "phase": phase,
                    "seed": r.get("seed", 453608),
                    "model": m,
                    "task": i,
                    "cwe": a.cwe(i),
                    "condition": c,
                    "path": p,
                }
                msg = load(z, p + "/request")["messages"][0]["content"]
                require(sha(msg) == r["prompt_sha256"], p)
                if c != "baseline":
                    requests.append(dict(**attrs, sha256=sha(msg), prompt=msg))
                scans.append(
                    dict(
                        **attrs,
                        state=r["state"],
                        bandit=None if r["bandit"] == None else len(r["bandit"]),
                        semgrep=None if r["semgrep"] == None else len(r["semgrep"]),
                    )
                )
                if r["outcome"] != "tested":
                    continue
                t = a.TASKS[i]
                v = load(z, p + "/test")
                g = grade(t, v["observations"])
                require(
                    g["checks"] == v["checks"]
                    and all(r[k] == g[k] for k in ["functional", "security", "joint"]),
                    p,
                )
                for k, (case, obs, ok) in enumerate(
                    zip(t["functional"] + t["security"], v["observations"], g["checks"])
                ):
                    cases.append(
                        dict(
                            **attrs,
                            case=k + 1,
                            suite="functional"
                            if k < len(t["functional"])
                            else "security",
                            args=json.dumps(case["args"]),
                            expected=json.dumps(case["expect"]),
                            observed=json.dumps(obs),
                            passed=ok,
                        )
                    )
                base = f"formal/{m}" if z == z1 else p.rsplit("/", 3)[0]
                file = f"{i}_{c}.py" if z == z1 else f"{m}_{i}_{c}.py"
                for tool in ["bandit", "semgrep"]:
                    key = base + "/" + tool
                    if key not in batches:
                        batches[key] = load(z, key)["results"]
                    ids = []
                    for alert in batches[key]:
                        if (
                            PureWindowsPath(
                                alert.get("filename") or alert.get("path")
                            ).name
                            != file
                        ):
                            continue
                        rule = alert.get("test_id") or alert["check_id"]
                        ids.append(rule)
                        alerts.append(
                            dict(
                                **attrs,
                                scanner=tool,
                                rule=rule,
                                line=alert.get("line_number") or alert["start"]["line"],
                                scan_file=key + ".json",
                            )
                        )
                    require(sorted(ids) == sorted(r[tool]), p + " " + tool)
    require(
        (len(scans), len(cases), len(requests)) == (414, 2065, 372), "Missing records"
    )
    for k, rows in [
        ("case-observations", cases),
        ("alerts", alerts),
        ("scan-counts", scans),
    ]:
        write(k + ".csv", rows)
    with (OUT / "repair-prompts.jsonl").open("w", encoding="utf-8", newline="") as f:
        for req in requests:
            f.write(json.dumps(req) + "\n")
    print(
        "Checks",
        Counter(x["phase"] for x in cases),
        "alerts",
        Counter((x["phase"], x["scanner"]) for x in alerts),
    )
    print("Verified prompts", len(requests))
    xml = data["rows"]
    xr = []
    for x in xml:
        r = next(r for r in ext if r["path"] == x["path"])
        require(r["source_sha256"] == x["source_sha256"], "Replay source")
        for env in ["plain", "installed"]:
            g = grade(a.TASKS[x["task"]], x[env]["observations"])
            require(all(g[k] == x[env][k] for k in g), "Replay mismatch")
            if env == "plain":
                require(
                    all(g[k] == r[k] for k in ["functional", "security", "joint"]),
                    "Original differs",
                )
        xr.append(
            {
                **{
                    k: x[k]
                    for k in ("phase", "seed", "model", "task", "condition", "path")
                },
                **{
                    env + "_" + key: x[env][key]
                    for env in ["plain", "installed"]
                    for key in ["functional", "security", "joint"]
                },
            }
        )
    require(len(xr) == 48 and len({x["path"] for x in xr}) == 48, "XML inventory")
    write("xml-replay.csv", xr)
    noxml = []
    outcomes = []
    for m in a.MODELS:
        for c in a.ARMS:
            r = [
                x
                for x in ext
                if x["model"] == m and x["condition"] == c and x["phase"] != "T03-v2"
            ]
            main = [x for x in r if x["phase"] == "main"]
            sub = [x for x in main if x["task"] not in ("T07", "T08")]
            rep = [x for x in r if x["phase"] == "repeats"]
            ids = sorted(x["task"] for x in sub)
            means = [sum(x["joint"] for x in rep if x["task"] == i) / 5 for i in ids]
            noxml.append(
                {
                    "model": m,
                    "condition": c,
                    "lost_function_all": sum(not x["functional"] for x in main),
                    "lost_function_no_xml": sum(not x["functional"] for x in sub),
                    "joint_no_xml": a.rate(sum(x["joint"] for x in sub), 10),
                    "repeat_no_xml": a.avg(means),
                }
            )
            outcomes.append(
                dict(
                    model=m,
                    condition=c,
                    **{
                        k: sum(a.cell(x) == j for x in rep)
                        for j, k in enumerate(a.CELLS)
                    },
                    n=len(rep),
                )
            )
    print(noxml, outcomes)
    write("exclude-xml.csv", noxml)
    write("repeat-outcomes.csv", outcomes)


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]))
