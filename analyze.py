"""Verify the recorded run and reproduce the data tables. No model code is executed."""

import csv
import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "study"))
import experiment as ex
from benchmark import TASKS, grade, lock, require, sha

OUT = ROOT / "results"
METHODS = ex.BRANCHES


def verify(archive):
    def j(key):
        return json.loads(z.read("formal/" + key + ".json"))

    def file(x):
        return PureWindowsPath(x).name

    with zipfile.ZipFile(archive) as z:
        require(
            len(set(z.namelist())) == len(z.namelist()) and not z.testzip(),
            "Damaged archive",
        )
        m2 = json.loads(z.read("M2-status.json"))
        manifest = j("manifest")
        require(m2["status"] == "PASS" and m2["mode"] == "docker", "M2 unavailable")
        require(m2["files"] == manifest["files"] == lock(), "Study file mismatch")
        require(
            all(m2[x] == manifest[x] for x in ["image", "bandit", "semgrep", "python"]),
            "Environment changed",
        )
        require(
            m2["rows"] == ex.read(ROOT / "validation" / "controls.json")["rows"],
            "Unexpected controls",
        )
        require(manifest["options"] == ex.OPTIONS, "Changed options")
        pilot = ex.read(ROOT / "pilot" / "M1-status.json")
        rows = j("results")
        index = {(r["model"], r["task"], r["condition"]): r for r in rows}
        require(len(rows) == len(index) == 120, "Inventory mismatch")
        nchecks = 0
        for model, tag in ex.MODELS.items():
            require(
                pilot["models"][model]["digest"] == manifest["models"][model], model
            )
            b, s = j(model + "/bandit"), j(model + "/semgrep")
            require(not b["errors"] and not s["errors"], "Scan error")
            expected = {
                r["task"] + "_" + r["condition"] + ".py"
                for r in rows
                if r["model"] == model and r["state"] == "ok"
            }
            require(
                expected
                == {file(f) for f in b["metrics"] if f.endswith(".py")}
                == {file(f) for f in s["paths"]["scanned"]},
                "Scan coverage differs",
            )
            for t in TASKS:
                base = guide = parent = None
                for c in METHODS:
                    r = index[model, t["id"], c]
                    prefix = f"{model}/{t['id']}/{c}/"
                    q, reply, meta, test = [
                        j(prefix + x) for x in ["request", "response", "meta", "test"]
                    ]
                    text, state = ex.parse(reply)
                    p = ex.prompt(t, base, guide if c == "guided" else None)
                    require(
                        q["messages"] == [dict(role="user", content=p)]
                        and q["model"] == tag
                        and q["options"] == ex.OPTIONS,
                        prefix + "prompt mismatch",
                    )
                    require(
                        all(r[k] == v for k, v in meta.items())
                        and r["prompt_sha256"] == sha(p)
                        and r["parent_sha256"] == parent,
                        prefix + "metadata",
                    )
                    require(
                        r["source_sha256"] == sha(text) == test["source_sha256"]
                        and text.encode()
                        == z.read("formal/" + prefix + "candidate.txt"),
                        prefix + "source mismatch",
                    )
                    require(
                        state == r["state"] and test["outcome"] == r["outcome"],
                        prefix + "state",
                    )
                    if state == "ok":
                        result = grade(t, test["observations"])
                        require(
                            all(test[k] == v for k, v in result.items()),
                            prefix + "test mismatch",
                        )
                        nchecks += len(result["checks"])
                        filename = t["id"] + "_" + c + ".py"
                        bs = [
                            a["test_id"]
                            for a in b["results"]
                            if file(a["filename"]) == filename
                        ]
                        ss = [
                            a["check_id"]
                            for a in s["results"]
                            if file(a["path"]) == filename
                        ]
                        require(
                            r["bandit"] == bs and r["semgrep"] == ss,
                            prefix + "scan mismatch",
                        )
                    else:
                        require(
                            not r["joint"]
                            and all(
                                r[x] is None
                                for x in ["functional", "security", "bandit", "semgrep"]
                            ),
                            prefix + "missing data",
                        )
                    require(
                        all(
                            r[x] == test[x] for x in ["functional", "security", "joint"]
                        ),
                        prefix + "grade mismatch",
                    )
                    if c == "baseline":
                        base, parent = text, sha(text)
                        guide = {"status": "unavailable because baseline was invalid"}
                        if state == "ok":
                            rep = j(prefix + "bandit")
                            require(
                                not rep["errors"]
                                and sorted(x["test_id"] for x in rep["results"])
                                == sorted(bs),
                                prefix + "feedback",
                            )
                            guide = [
                                dict(
                                    rule=x["test_id"],
                                    line=x["line_number"],
                                    message=x["issue_text"],
                                    severity=x["issue_severity"],
                                    confidence=x["issue_confidence"],
                                )
                                for x in rep["results"]
                            ]
        require(ex.summarize(rows) == j("summary"), "Summary mismatch")
        original = list(
            csv.DictReader(z.read("formal/results.csv").decode().splitlines())
        )
        require(len(original) == len(rows), "CSV length mismatch")
        for r, record in zip(rows, original):
            require(
                record
                == {
                    k: "|".join(v)
                    if isinstance(v, list)
                    else ("" if v is None else str(v))
                    for k, v in r.items()
                },
                "CSV differs",
            )
        print(
            "Validated 40 matched triplets, 120 prompts and outputs,",
            nchecks,
            "recorded case results.",
        )
        return rows, dict(
            zip_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
            members=len(z.namelist()),
            observations=nchecks,
            controls=len(m2["rows"]),
            manifest=manifest,
        )


def exact(a, b):
    n = a + b
    if n == 0:
        return None
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / (2**n))


def csvout(name, rows):
    with (OUT / (name + ".csv")).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(
                {k: "|".join(v) if isinstance(v, list) else v for k, v in r.items()}
            )


def analyze(rows):
    triples = {(r["model"], r["task"]): {} for r in rows}
    for r in rows:
        triples[r["model"], r["task"]][r["condition"]] = r
    pairs = []
    strata = []
    tables = []
    changes = []
    matrix = []
    for (m, t), g in sorted(triples.items()):
        item = dict(model=m, task=t)
        for c, r in g.items():
            item[c] = (
                "pass"
                if r["joint"]
                else "format"
                if r["state"] != "ok"
                else "functional only"
                if r["functional"]
                else "security only"
                if r["security"]
                else "neither"
            )
        item["baseline_feedback"] = (
            "unavailable"
            if g["baseline"]["bandit"] is None
            else "flagged"
            if g["baseline"]["bandit"]
            else "empty"
        )
        matrix.append(item)
    for m in [*ex.MODELS, "combined"]:
        groups = [
            list(g[c] for c in METHODS)
            for (v, t), g in triples.items()
            if m in (v, "combined")
        ]
        for label, sub in [
            ("all", groups),
            ("flagged", [x for x in groups if x[0]["bandit"]]),
            ("empty", [x for x in groups if x[0]["bandit"] == []]),
            ("unavailable", [x for x in groups if x[0]["bandit"] is None]),
            (
                "both_tested",
                [x for x in groups if all(r["state"] == "ok" for r in x[1:])],
            ),
        ]:
            a = sum(s["joint"] and not g["joint"] for _, s, g in sub)
            b = sum(g["joint"] and not s["joint"] for _, s, g in sub)
            both = sum(s["joint"] and g["joint"] for _, s, g in sub)
            pairs.append(
                dict(
                    model=m,
                    subset=label,
                    n=len(sub),
                    both=both,
                    self_only=a,
                    guided_only=b,
                    neither=len(sub) - both - a - b,
                    gain_pp=round(100 * (b - a) / len(sub), 4) if sub else None,
                    exact_p=exact(a, b) if label == "all" and m != "combined" else None,
                )
            )
        for i, c in enumerate(METHODS):
            sub = [g[i] for g in groups]
            tables.append(
                dict(
                    model=m,
                    condition=c,
                    n=len(sub),
                    tested=sum(r["state"] == "ok" for r in sub),
                    functional=sum(r["functional"] is True for r in sub),
                    security=sum(r["security"] is True for r in sub),
                    joint=sum(r["joint"] for r in sub),
                    bandit_flagged=sum(bool(r["bandit"]) for r in sub),
                    bandit_alerts=sum(len(r["bandit"] or []) for r in sub),
                    semgrep_flagged=sum(bool(r["semgrep"]) for r in sub),
                    semgrep_alerts=sum(len(r["semgrep"] or []) for r in sub),
                    clean_security_failed=sum(
                        r["bandit"] == [] and r["security"] is False for r in sub
                    ),
                )
            )
            if i == 0:
                continue
            z = [(g[0], g[i]) for g in groups]
            changes.append(
                dict(
                    model=m,
                    condition=c,
                    identical=sum(
                        a["source_sha256"] == b["source_sha256"] for a, b in z
                    ),
                    eligible=sum(
                        a["functional"] is True and a["security"] is False for a, b in z
                    ),
                    repaired=sum(
                        a["functional"] is True
                        and a["security"] is False
                        and b["joint"]
                        for a, b in z
                    ),
                    joint_gained=sum(not a["joint"] and b["joint"] for a, b in z),
                    joint_lost=sum(a["joint"] and not b["joint"] for a, b in z),
                    lost_function=sum(
                        a["functional"] is True and b["functional"] is False
                        for a, b in z
                    ),
                    lost_security=sum(
                        a["security"] is True and b["security"] is False for a, b in z
                    ),
                    lost_to_format=sum(a["joint"] and b["state"] != "ok" for a, b in z),
                    flagged_rescanned=sum(
                        bool(a["bandit"]) and b["bandit"] is not None for a, b in z
                    ),
                    cleared=sum(bool(a["bandit"]) and b["bandit"] == [] for a, b in z),
                    cleared_pass=sum(
                        bool(a["bandit"]) and b["bandit"] == [] and b["joint"]
                        for a, b in z
                    ),
                    new_rule_cases=sum(
                        any(
                            a[k] != None
                            and b[k] != None
                            and bool(set(b[k]) - set(a[k]))
                            for k in ["bandit", "semgrep"]
                        )
                        for a, b in z
                    ),
                )
            )
    for name, data in [
        ("observations", rows),
        ("pairs", pairs),
        ("scores", tables),
        ("transitions", changes),
        ("task-matrix", matrix),
    ]:
        csvout(name, data)
    print("Tables written to", OUT)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    if len(sys.argv) > 1:
        rows, audit = verify(Path(sys.argv[1]))
        ex.save(OUT / "audit.json", audit)
        ex.save(OUT / "records.json", rows)
    else:
        rows = ex.read(OUT / "records.json")
    analyze(rows)
