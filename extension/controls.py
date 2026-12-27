"""Independent preflight. The Windows runner also checks these in the original Docker image."""

from importlib.metadata import version

import rescore as r

b = r.b
if __name__ == "__main__":
    files = {t["id"] + ".py": t["weak"] for t in b.TASKS}
    ba, se = b.batch_scan(files)
    rows = []
    for t in b.TASKS:
        i = t["id"]
        alerts, secondary = b.findings(ba, se, i + ".py")
        if not alerts:
            continue
        v = r.run(t, t["weak"], False)
        print(i, alerts, v["functional"], v["security"])
        b.require(v["functional"] and not v["security"], i + " not eligible")
        rows.append(
            dict(
                task=i,
                source_sha256=b.sha(t["weak"]),
                bandit=alerts,
                semgrep=secondary,
                **v,
            )
        )
    b.require([x["task"] for x in rows] == r.plan["ids"], "unexpected flagged set")
    b.save(
        r.root / "evidence/weak.json",
        {
            "bandit": version("bandit"),
            "semgrep": version("semgrep"),
            "runtime": "ns.sh plain",
            "rows": rows,
        },
    )
    b.save(r.root / "evidence/weak-bandit.json", ba)
    b.save(r.root / "evidence/weak-semgrep.json", se)
