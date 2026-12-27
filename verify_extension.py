"""Verify both archives without executing candidate text. Optional --rescan uses the pinned tools."""

import csv
import hashlib
import json
import os
import sys
import zipfile
from collections import Counter
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parent
EXT = ROOT / "extension"
OUT = ROOT / "results" / "extension"
sys.path.insert(0, str(EXT))
import analysis as a

working_dir = Path.cwd()
import extend as e
from benchmark import grade, lock, sha
from scanners import require

os.chdir(working_dir)


def check(b, msg):
    require(b, "Evidence mismatch: " + str(msg))


def same(d, expected, where):
    check(all(d[k] == v for k, v in expected.items()), where)


def guidance(flags):
    return [
        {
            "rule": x["test_id"],
            "line": x["line_number"],
            "message": x["issue_text"],
            "severity": x["issue_severity"],
            "confidence": x["issue_confidence"],
        }
        for x in flags
    ]


def name(s):
    return PureWindowsPath(s).name


def verify(first, second, rescan):
    check(e.digest(first) == e.AUDIT["zip_sha256"], "original ZIP")
    check(e.ORIG["files"] == lock(), "study lock")
    z = zipfile.ZipFile(second)

    def rd(s):
        return json.loads(z.read("run/" + s + ".json"))

    inventory = rd("checksums")
    check(
        not z.testzip()
        and len(inventory) + 1 == len(z.namelist())
        and set(z.namelist()) == set(inventory) | {"run/checksums.json"},
        "ZIP inventory",
    )
    for p, v in inventory.items():
        check(hashlib.sha256(z.read(p)).hexdigest() == v, p)
    mf = rd("manifest")
    same(
        mf,
        {
            "original": e.ORIG,
            "plan": e.PLAN,
            "archive": e.AUDIT["zip_sha256"],
            "image": e.IMG,
            "python": e.ORIG["python"],
            "ollama": e.ORIG["ollama"],
        },
        "manifest",
    )
    for f, h in mf["hashes"].items():
        check(inventory[f] == h and (EXT / f).read_bytes() == z.read(f), f)
    rows = rd("records")
    by = {
        (x["phase"], x["seed"], x["model"], x["task"], x["condition"]): x for x in rows
    }
    check(len(rows) == len(by) == 294, "inventory size")

    def scans(base, files):
        ba, se = rd(base + "/bandit"), rd(base + "/semgrep")
        check(
            ba["errors"] == se["errors"] == []
            and {name(s) for s in ba["metrics"] if s != "_totals"}
            == set(files)
            == {name(s) for s in se["paths"]["scanned"]},
            base,
        )
        return {
            f: (
                [x for x in ba["results"] if name(x["filename"]) == f],
                [x["check_id"] for x in se["results"] if name(x["path"]) == f],
            )
            for f in files
        }

    initial = scans("controls", [i + ".py" for i in e.PLAN["ids"]])
    ctrls = {}
    for i in e.PLAN["ids"]:
        t = e.TASKS[i]
        ctrl = rd("controls/" + i)
        flags, sg = initial[i + ".py"]
        same(
            ctrl,
            dict(
                task=i,
                original=t["weak"],
                source_sha256=sha(t["weak"]),
                bandit=[x["test_id"] for x in flags],
                semgrep=sg,
                guidance=guidance(flags),
                **grade(t, ctrl["observations"]),
            ),
            i,
        )
        check(flags and ctrl["functional"] and not ctrl["security"], i)
        ctrls[i] = ctrl
    sources = {}
    total = 0
    for phase in ("T03-v2", "main", "repeats"):
        audit = phase == "T03-v2"
        settings = e.PLAN["main" if audit else phase]
        for seed in settings["seeds"]:
            base = phase if audit else phase + "/" + str(seed)
            ids = ["T03"] if audit else e.PLAN["ids"]
            entries = [
                (m, i, c)
                for m in e.MODELS
                for i in ids
                for c in (a.ALL if audit else a.ARMS)
            ]
            scan = scans(base, ["_".join(u) + ".py" for u in entries])
            batch = []
            for m, i, c in entries:
                f = f"{m}_{i}_{c}" + ".py"
                path = f"{base}/{m}/{i}/{c}"
                row = by[phase, seed, m, i, c]
                batch.append(row)
                t = e.TASKS[i]
                parent = None
                hint = None
                if audit and c != "baseline":
                    root = base + "/" + m + "/T03/baseline"
                    parent = z.read("run/" + root + "/candidate.txt").decode()
                    if c == "guided":
                        single = rd(root + "/bandit")
                        check(
                            not single["errors"]
                            and guidance(single["results"])
                            == guidance(scan[m + "_T03_baseline.py"][0]),
                            root,
                        )
                        hint = guidance(single["results"])
                elif not audit:
                    parent = t["weak"]
                    if c == "guided":
                        hint = ctrls[i]["guidance"]
                prompt = e.ex.prompt(t, parent, hint)
                opt = dict(e.OPTIONS, seed=seed, temperature=settings["temperature"])
                req = rd(path + "/request")
                check(
                    req
                    == {
                        "model": e.MODELS[m],
                        "messages": [{"role": "user", "content": prompt}],
                        "options": opt,
                        "stream": False,
                        "keep_alive": "15m",
                    },
                    path + " request",
                )
                reply = rd(path + "/response")
                src, state = e.ex.parse(reply)
                check(
                    reply["model"] == req["model"]
                    and state == "ok"
                    and src.encode() == z.read("run/" + path + "/candidate.txt"),
                    path + " source",
                )
                sources[f"case{len(sources):03}.py"] = (src, row)
                meta = {
                    "task": i,
                    "model": m,
                    "condition": c,
                    "source_sha256": sha(src),
                    "parent_sha256": sha(parent) if parent else None,
                    "prompt_sha256": sha(prompt),
                    "state": state,
                    "seconds": round(reply["total_duration"] / 1e9, 3),
                    "tokens": reply["eval_count"],
                    "input_tokens": reply["prompt_eval_count"],
                }
                check(meta == rd(path + "/meta"), path + " meta")
                test = rd(path + "/test")
                g = grade(t, test["observations"])
                total += len(g["checks"])
                same(
                    test,
                    dict(**g, outcome="tested", source_sha256=sha(src)),
                    path + " grade",
                )
                g.pop("checks")
                flags, sg = scan[f]
                same(
                    row,
                    dict(
                        **meta,
                        **g,
                        seed=seed,
                        temperature=opt["temperature"],
                        outcome="tested",
                        cwe=a.cwe(i),
                        path=path,
                        bandit=[x["test_id"] for x in flags],
                        semgrep=sg,
                    ),
                    path + " row",
                )
            check(rd(base + "/rows") == batch, base + " rows")
    if rescan:
        for tool in ["bandit", "semgrep"]:
            check(e.b.version(tool) == e.ORIG[tool], tool)
        ba, se = e.b.batch_scan({f: src for f, (src, _) in sources.items()})
        for f, (_, r) in sources.items():
            alerts, sg = e.b.findings(ba, se, f)
            check(
                sorted(alerts) == sorted(r["bandit"])
                and sorted(sg) == sorted(r["semgrep"]),
                f,
            )
        print("Both independent static scans matched all 294 candidates.")
    for r in rows:
        if r["phase"] == "T03-v2":
            continue
        for k in ["bandit", "semgrep"]:
            check(not set(r[k]) - set(ctrls[r["task"]][k]), "unexpected new rule")

    def table(key):
        return list(
            csv.DictReader(
                z.read("run/" + key + ".csv").decode("utf-8-sig").splitlines()
            )
        )

    attempts = table("attempts")
    check(len(attempts) == len(rows), "attempt count")
    for rec, x in zip(attempts, rows):
        expected = {
            **x,
            "classification": a.CELLS[a.cell(x)],
            "bandit": json.dumps(x["bandit"]),
        }
        check(
            all(str(expected[k]) == v for k, v in rec.items()),
            x["path"] + " attempt CSV",
        )
    for key, phase, n in [("task-means", "repeats", 48), ("outcomes", "main", 4)]:
        records = table(key)
        check(
            len(records)
            == len({(w["model"], w["condition"], w.get("task")) for w in records})
            == n,
            key,
        )
        for w in records:
            g = [
                x
                for x in rows
                if x["phase"] == phase
                and x["model"] == w["model"]
                and x["condition"] == w["condition"]
                and x["task"] == w.get("task", x["task"])
            ]
            d = 5 if phase == "repeats" else 1
            check(len(g) == (5 if d == 5 else 12), key)
            wins = sum(x["joint"] for x in g)
            check(float(w["joint"]) == wins / d, key)
            for j, field in enumerate(a.CELLS):
                check(float(w[field]) == sum(a.cell(x) == j for x in g) / d, key)
            if d == 1:
                check(
                    (float(w["low"]), float(w["high"])) == a.wilson(wins, 12), "Wilson"
                )
    result = {
        "archive_sha256": e.digest(second),
        "checksums": len(inventory),
        "input_controls": len(ctrls),
        "control_checks": sum(len(x["checks"]) for x in ctrls.values()),
        "attempts": Counter(x["phase"] for x in rows),
        "case_observations": total,
        "matching_prompts": len(rows),
        "matching_grades": len(rows),
    }
    print(result)
    OUT.mkdir(exist_ok=True, parents=True)
    e.save(OUT / "verification.json", result)
    for file in ("attempts.csv", "task-means.csv", "outcomes.csv", "records.json"):
        (OUT / file).write_bytes(z.read("run/" + file))
    summarize(rows)
    # Keep Git's LF convention for regenerated text, preserving original archive bytes.
    for filename in (
        "verification.json",
        "attempts.csv",
        "task-means.csv",
        "outcomes.csv",
        "records.json",
        "paired.csv",
        "summary.csv",
        "tasks.csv",
    ):
        p = OUT / filename
        p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n"))
    z.close()


def summarize(rows):
    stats = []
    tests = []
    taskrows = []
    for m in a.MODELS:
        rates = []
        for c in a.ARMS:
            main = [
                x
                for x in rows
                if x["model"] == m and x["condition"] == c and x["phase"] == "main"
            ]
            rep = [
                x
                for x in rows
                if x["model"] == m and x["condition"] == c and x["phase"] == "repeats"
            ]
            avg = []
            for i in e.PLAN["ids"]:
                g = [x for x in rep if x["task"] == i]
                check(len(g) == 5, i)
                avg.append(sum(x["joint"] for x in g) / 5)
                r = next(r for r in main if r["task"] == i)
                taskrows.append(
                    {
                        "model": m,
                        "condition": c,
                        "task": i,
                        "cwe": r["cwe"],
                        "functional": r["functional"],
                        "security": r["security"],
                        "joint": r["joint"],
                        "classification": a.CELLS[a.cell(r)],
                        "repeat_mean": avg[-1],
                    }
                )
            rates.append(
                ([int(x["joint"]) for x in sorted(main, key=lambda r: r["task"])], avg)
            )
            stats.append(
                dict(
                    model=m,
                    condition=c,
                    **{
                        k: a.rate(sum(r[k] for r in main), 12)
                        for k in ["functional", "security", "joint"]
                    },
                    **{a.CELLS[n]: sum(a.cell(r) == n for r in main) for n in range(4)},
                    repeat_joint=a.avg(avg),
                )
            )
        s, g = rates
        b = sum(i > j for i, j in zip(s[0], g[0]))
        d = sum(i < j for i, j in zip(s[0], g[0]))
        tests.append(
            {
                "model": m,
                "both": sum(s[0]) - b,
                "self_only": b,
                "guided_only": d,
                "neither": 12 - sum(s[0]) - d,
                "exact_p": a.exact(b, d),
                "main_difference": a.diff([j - i for i, j in zip(s[0], g[0])]),
                "repeat_difference": a.diff([j - i for i, j in zip(s[1], g[1])]),
            }
        )
    for f, data in [("paired", tests), ("summary", stats), ("tasks", taskrows)]:
        a.writecsv(OUT / (f + ".csv"), data)


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit("Usage: python verify_extension.py FIRST.zip SECOND.zip [--rescan]")
    verify(Path(sys.argv[1]), Path(sys.argv[2]), "--rescan" in sys.argv)
