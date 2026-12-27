"""Run against the original local Ollama models. No changes to study/*.py."""

import hashlib
import json
import os
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "study"))
import benchmark as b
import experiment as ex
from benchmark import save, sha
from client import MODELS, OPTIONS, api, installed
from experiment import read
from scanners import require

RUN = ROOT / "run"
PLAN = read(ROOT / "design.json")
AUDIT = read(ROOT / "results/audit.json")
ORIG = AUDIT["manifest"]
IMG = ORIG["image"]
TASKS = {t["id"]: dict(t) for t in b.TASKS}
TASKS["T03"]["prompt"] += PLAN["T03_suffix"]
ARMS = ex.BRANCHES[1:]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify():
    require(sys.version_info[:2] == (3, 12), "Use Python 3.12")
    require(
        b.lock() == ORIG["files"] and OPTIONS == ORIG["options"],
        "Study code, tests or options changed",
    )
    require(
        digest(ROOT / "IS864-results.zip") == AUDIT["zip_sha256"],
        "Original archive changed",
    )
    require(
        read(ROOT / "evidence/rescore.json")["plan"]
        == sha((ROOT / "design.json").read_text()),
        "Design drift",
    )
    with zipfile.ZipFile(ROOT / "IS864-results.zip") as z:
        require(
            json.loads(z.read("formal/results.json"))
            == read(ROOT / "results/records.json"),
            "Original records changed",
        )
    for tool in ("bandit", "semgrep"):
        require(b.version(tool) == ORIG[tool], tool + " changed")
    for m, tag in MODELS.items():
        check = installed(tag)
        require(
            check and check["digest"] == ORIG["models"][m],
            "Missing or changed model " + tag,
        )
    image = subprocess.check_output(
        ["docker", "image", "inspect", IMG, "--format", "{{.Id}}"],
        text=True,
        timeout=30,
    ).strip()
    require(image == IMG, "Original Docker image unavailable")
    manifest = {
        "original": ORIG,
        "image": image,
        "ollama": api("version")["version"],
        "python": platform.python_version(),
        "plan": PLAN,
        "archive": AUDIT["zip_sha256"],
        "hashes": {
            f: digest(ROOT / f)
            for f in [
                "extend.py",
                "design.json",
                "analysis.py",
                "evidence/rescore.json",
                "evidence/weak.json",
            ]
        },
    }
    for key in ("ollama", "python"):
        if manifest[key] != ORIG[key]:
            print("Recorded version change", key, ORIG[key], "->", manifest[key])
    dest = RUN / "manifest.json"
    if dest.exists():
        require(
            read(dest) == manifest, "Environment or protocol changed since first launch"
        )
    else:
        require(
            not list(RUN.glob("**/response.json")),
            "Missing manifest for cached responses",
        )
        save(dest, manifest)
    (RUN / "packages.txt").write_bytes(
        subprocess.check_output([sys.executable, "-m", "pip", "freeze"])
    )


def controls():
    print("Rechecking the weak controls in Docker before Experiment 2.")
    keys = PLAN["ids"]
    prev = {x["task"]: x for x in read(ROOT / "evidence/weak.json")["rows"]}
    ba, se = b.batch_scan({i + ".py": TASKS[i]["weak"] for i in keys})
    save(RUN / "controls/bandit.json", ba)
    save(RUN / "controls/semgrep.json", se)
    feedback = {}
    for i in keys:
        t = TASKS[i]
        code = t["weak"]
        flags, secondary = b.findings(ba, se, i + ".py")
        require(
            flags
            and sorted(flags) == sorted(prev[i]["bandit"])
            and sha(code) == prev[i]["source_sha256"],
            i + " control drift",
        )
        values = b.isolated(b.request(t, code), IMG)
        g = b.grade(t, values)
        require(g["functional"] and not g["security"], i + " ineligible control")
        feedback[i] = [
            {
                "rule": x["test_id"],
                "line": x["line_number"],
                "message": x["issue_text"],
                "severity": x["issue_severity"],
                "confidence": x["issue_confidence"],
            }
            for x in ba["results"]
            if Path(x["filename"]).name == i + ".py"
        ]
        save(
            RUN / "controls" / (i + ".json"),
            dict(
                task=i,
                original=code,
                source_sha256=sha(code),
                bandit=flags,
                semgrep=secondary,
                guidance=feedback[i],
                observations=values,
                **g,
            ),
        )
        print(i, ",".join(flags), "functional PASS, security FAIL")
    return feedback


def score(batch, items):
    def name(r):
        return "_".join([r["model"], r["task"], r["condition"]]) + ".py"

    files = {name(r): code for t, r, code in items if r["state"] == "ok"}
    if files:
        ba, se = b.batch_scan(files)
        save(batch / "bandit.json", ba)
        save(batch / "semgrep.json", se)
    out = []
    for t, r, code in items:
        flags, other = (
            b.findings(ba, se, name(r)) if r["state"] == "ok" else (None, None)
        )
        v = ex.evaluate(t, r, code, IMG)
        if v["outcome"] == "tested":
            require(
                b.grade(t, v["observations"])["checks"] == v["checks"],
                "Cached test mismatch",
            )
            v.update(b.grade(t, v["observations"]))
        r.update(
            {k: v[k] for k in ["functional", "security", "joint", "outcome"]},
            bandit=flags,
            semgrep=other,
            cwe=t["source"].split("_")[0],
            path=(batch / r["model"] / r["task"] / r["condition"])
            .relative_to(RUN)
            .as_posix(),
        )
        out.append(r)
        print("Score", r["path"], v["outcome"], flush=True)
    save(batch / "rows.json", out)
    return out


def generate():
    rows = []
    ex.STUDY = RUN / "T03-v2"
    ex.OPTIONS = OPTIONS.copy()
    items = []
    for m, tag in MODELS.items():
        print("T03 v2 baseline and both repairs", m)
        for r, src in ex.group(TASKS["T03"], m, tag):
            r.update(phase="T03-v2", seed=OPTIONS["seed"], temperature=0)
            items.append((TASKS["T03"], r, src))
    rows += score(ex.STUDY, items)
    feedback = controls()
    for phase in ["main", "repeats"]:
        for seed in PLAN[phase]["seeds"]:
            ex.STUDY = RUN / phase / str(seed)
            ex.OPTIONS = dict(
                OPTIONS, temperature=PLAN[phase]["temperature"], seed=seed
            )
            items = []
            for m, tag in MODELS.items():
                for i in PLAN["ids"]:
                    t = TASKS[i]
                    base = t["weak"]
                    for c in ARMS:
                        print(
                            f"{len(rows) + len(items) + 1}/294  {phase} {seed} {m} {i} {c}",
                            flush=True,
                        )
                        msg = ex.prompt(t, base, feedback[i] if c == "guided" else None)
                        r, src = ex.run_one(t, m, tag, c, msg, sha(base))
                        r.update(
                            phase=phase,
                            seed=seed,
                            temperature=ex.OPTIONS["temperature"],
                        )
                        items.append((t, r, src))
            rows += score(ex.STUDY, items)
    return rows


def check(rows):
    expected = {("T03-v2", 453608, m, "T03", c) for m in MODELS for c in ex.BRANCHES}
    expected.update(
        (p, s, m, i, c)
        for p in ["main", "repeats"]
        for s in PLAN[p]["seeds"]
        for m in MODELS
        for i in PLAN["ids"]
        for c in ARMS
    )
    require(
        len(rows) == len(expected) == 294
        and {
            (r["phase"], r["seed"], r["model"], r["task"], r["condition"]) for r in rows
        }
        == expected,
        "Incomplete run",
    )
    for r in rows:
        p = RUN / r["path"]
        reply = read(p / "response.json")
        req = read(p / "request.json")
        src, state = ex.parse(reply)
        t = TASKS[r["task"]]
        opt = dict(OPTIONS, temperature=r["temperature"], seed=r["seed"])
        require(
            req["options"] == opt
            and req["model"] == MODELS[r["model"]]
            and state == r["state"]
            and sha(src) == r["source_sha256"]
            and src.encode() == (p / "candidate.txt").read_bytes(),
            "Response mismatch",
        )
        if r["phase"] != "T03-v2":
            ctl = read(RUN / "controls" / (r["task"] + ".json"))
            msg = ex.prompt(
                t, t["weak"], ctl["guidance"] if r["condition"] == "guided" else None
            )
            require(
                req["messages"] == [{"role": "user", "content": msg}]
                and r["parent_sha256"] == sha(t["weak"]),
                "Pair mismatch",
            )
        require(
            sha(req["messages"][0]["content"]) == r["prompt_sha256"], "Prompt mismatch"
        )


def finish(rows):
    check(rows)
    save(RUN / "records.json", rows)
    import analysis

    analysis.render(rows)
    output = ROOT / "IS864-Extension-Results.zip"
    paths = [
        p
        for base in [RUN, ROOT / "evidence"]
        for p in base.rglob("*")
        if p.is_file() and p.suffix in (".txt", ".json", ".csv", ".html")
    ]
    paths += [
        ROOT / n
        for n in [
            "design.json",
            "extend.py",
            "analysis.py",
            "rescore.py",
            "controls.py",
            "ns.sh",
        ]
    ]
    paths = [p for p in paths if p.name != "checksums.json"]
    save(
        RUN / "checksums.json",
        {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
    )
    with zipfile.ZipFile(output.with_suffix(".tmp"), "w", zipfile.ZIP_DEFLATED) as z:
        for p in paths + [RUN / "checksums.json"]:
            z.write(p, p.relative_to(ROOT).as_posix())
    output.with_suffix(".tmp").replace(output)
    with zipfile.ZipFile(output) as z:
        require(z.testzip() is None, "Archive damaged")
    print("Complete. Upload", output)


if __name__ == "__main__":
    verify()
    finish(generate())
