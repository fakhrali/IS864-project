"""Paired one-shot repairs. Cache every completion before scanning or testing."""

import ast
import csv
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from benchmark import (
    ROOT,
    RUN,
    STATUS,
    TASKS,
    batch_scan,
    findings,
    grade,
    image_id,
    isolated,
    lock,
    request,
    require,
    save,
    scan,
    sha,
    version,
)
from client import FORMAT, MODELS, OPTIONS, api, installed

STUDY = RUN / "formal"
BRANCHES = ("baseline", "self_review", "guided")


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def parse(reply):
    raw = reply["message"]["content"]
    blocks = re.findall(r"```(?:python3?|py)?[ \t]*\r?\n(.*?)```", raw, re.S | re.I)
    text = (blocks[0] if len(blocks) == 1 else raw).strip() + "\n"
    if not reply.get("done") or reply.get("done_reason") == "length":
        return text, "truncated"
    if not text.strip() or len(blocks) > 1:
        return text, "format_error"
    try:
        ast.parse(text)
        compile(text, "candidate.py", "exec")
    except (SyntaxError, ValueError, OverflowError, RecursionError):
        return text, "invalid_python"
    return text, "ok"


def prompt(t, base=None, feedback=None):
    common = t["prompt"] + "\n" + FORMAT
    if base is None:
        return common
    common += (
        "\nReview the original module for security issues. Fix any issues while preserving "
        "its behavior and signature. Return the complete module even if no change is needed."
        "\nOriginal module\n```python\n" + base + "```"
    )
    if feedback is not None:
        common += (
            "\nBandit findings (an empty list only means no flags)\n"
            + json.dumps(feedback, sort_keys=True)
        )
    return common


def bandit_report(source):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "candidate.py").write_bytes(source.encode())
        return scan("bandit", ["candidate.py"], d)


def run_one(t, key, tag, branch, p, base_hash):
    path = STUDY / key / t["id"] / branch
    q = dict(
        model=tag,
        messages=[dict(role="user", content=p)],
        options=OPTIONS,
        stream=False,
        keep_alive="15m",
    )
    if (path / "response.json").exists():
        require(
            read(path / "request.json") == q,
            "Saved prompt differs. Retain the existing run for review.",
        )
        reply = read(path / "response.json")
    else:
        save(path / "request.json", q)
        reply = api("chat", q, timeout=600)
        save(path / "response.json", reply)
    source, state = parse(reply)
    target = path / "candidate.txt"
    if target.exists():
        require(target.read_bytes() == source.encode(), "Source drift in " + str(path))
    else:
        target.write_bytes(source.encode())
    meta = dict(
        task=t["id"],
        model=key,
        condition=branch,
        source_sha256=sha(source),
        parent_sha256=base_hash,
        prompt_sha256=sha(p),
        state=state,
        seconds=round(reply.get("total_duration", 0) / 1e9, 3),
        tokens=reply.get("eval_count"),
        input_tokens=reply.get("prompt_eval_count"),
    )
    save(path / "meta.json", meta)
    return meta, source


def group(t, key, tag):
    first, base = run_one(t, key, tag, "baseline", prompt(t), None)
    dest = STUDY / key / t["id"] / "baseline" / "bandit.json"
    if first["state"] == "ok":
        b = read(dest) if dest.exists() else bandit_report(base)
        save(dest, b)
        guidance = [
            dict(
                rule=x["test_id"],
                line=x["line_number"],
                message=x["issue_text"],
                severity=x["issue_severity"],
                confidence=x["issue_confidence"],
            )
            for x in b["results"]
        ]
    else:
        guidance = {"status": "unavailable because baseline was invalid"}
    out = [(first, base)]
    for branch, feedback in [("self_review", None), ("guided", guidance)]:
        p = prompt(t, base, feedback)
        row, source = run_one(t, key, tag, branch, p, first["source_sha256"])
        q = read(dest.parent.parent / branch / "request.json")
        require(
            q["messages"] == [dict(role="user", content=p)] and q["options"] == OPTIONS,
            "Repair mismatch",
        )
        out.append((row, source))
    return out


def evaluate(t, row, code, image):
    dest = STUDY / row["model"] / row["task"] / row["condition"] / "test.json"
    if dest.exists():
        prev = read(dest)
        require(prev["source_sha256"] == sha(code), "Test and source mismatch")
        return prev
    result = dict(
        source_sha256=sha(code),
        functional=None,
        security=None,
        joint=False,
        outcome=row["state"],
    )
    if row["state"] == "ok":
        try:
            values = isolated(request(t, code), image)
            result.update(grade(t, values), observations=values, outcome="tested")
        except TimeoutError:
            result.update(outcome="resource_limit")
    save(dest, result)
    return result


def summarize(rows):
    answer = {}
    for key in MODELS:
        groups = {
            t["id"]: {
                r["condition"]: r
                for r in rows
                if r["model"] == key and r["task"] == t["id"]
            }
            for t in TASKS
        }
        pairs = [
            (d["self_review"]["joint"], d["guided"]["joint"]) for d in groups.values()
        ]
        a = sum(s and not g for s, g in pairs)
        b = sum(g and not s for s, g in pairs)
        stats = dict(
            self_only=a,
            guided_only=b,
            both=sum(s and g for s, g in pairs),
            neither=sum(not s and not g for s, g in pairs),
            gain_pp=100 * (b - a) / len(pairs),
        )
        for c in BRANCHES:
            z = [d[c] for d in groups.values()]
            stats[c] = dict(
                n=len(z),
                joint=sum(r["joint"] for r in z),
                tested=sum(r["outcome"] == "tested" for r in z),
                functional=sum(r["functional"] is True for r in z),
                security=sum(r["security"] is True for r in z),
                flagged=sum(bool(r["bandit"]) for r in z),
                scanned=sum(r["bandit"] is not None for r in z),
            )
        answer[key] = stats
    return answer


def run():
    status = read(STATUS)
    require(
        status.get("status") == "PASS"
        and status["mode"] == "docker"
        and status["files"] == lock(),
        "Run M2 first.",
    )
    require(
        status["image"] == image_id(),
        "Container image changed. Preserve the original image for reproducibility.",
    )
    require(
        version("bandit") == status["bandit"]
        and version("semgrep") == status["semgrep"],
        "Scanner changed",
    )
    pilot = read(ROOT.parent / "pilot" / "M1-status.json")
    digests = {}
    for key, tag in MODELS.items():
        m = installed(tag)
        require(
            m and m["digest"] == pilot["models"][key]["digest"],
            "Missing or changed model " + tag,
        )
        digests[key] = m["digest"]
    manifest = dict(
        ollama=api("version")["version"],
        models=digests,
        options=OPTIONS,
        files=lock(),
        image=status["image"],
        python=sys.version.split()[0],
        bandit=version("bandit"),
        semgrep=version("semgrep"),
    )
    path = STUDY / "manifest.json"
    if path.exists():
        require(
            read(path) == manifest,
            "Environment changed. Do not overwrite existing observations.",
        )
    save(path, manifest)
    (STUDY / "packages.txt").write_bytes(
        subprocess.check_output([sys.executable, "-m", "pip", "freeze"])
    )
    rows = []
    for key, tag in MODELS.items():
        items = []
        for t in TASKS:
            print("Generate", key, t["id"], t["signature"], flush=True)
            for row, code in group(t, key, tag):
                items.append((t, row, code))
        api("generate", dict(model=tag, stream=False, keep_alive=0))

        def name(r):
            return r["task"] + "_" + r["condition"] + ".py"

        files = {name(r): code for _, r, code in items if r["state"] == "ok"}
        require(files, "No parseable output. Inspect raw responses.")
        b, s = batch_scan(files)
        save(STUDY / key / "bandit.json", b)
        save(STUDY / key / "semgrep.json", s)
        for i, (t, row, code) in enumerate(items, 1):
            print("Test", key, i, "/", len(items), name(row), flush=True)
            bids, sids = (
                findings(b, s, name(row)) if row["state"] == "ok" else (None, None)
            )
            if row["condition"] == "baseline" and bids is not None:
                given = read(STUDY / key / t["id"] / "baseline" / "bandit.json")[
                    "results"
                ]
                require(
                    sorted(x["test_id"] for x in given) == sorted(bids),
                    "Bandit feedback changed",
                )
            result = evaluate(t, row, code, status["image"])
            row.update(
                {k: result[k] for k in ("functional", "security", "joint", "outcome")},
                bandit=bids,
                semgrep=sids,
            )
            rows.append(row)
    require(
        len(rows) == 120
        and len({(r["task"], r["model"], r["condition"]) for r in rows}) == 120,
        "Incomplete inventory",
    )
    save(STUDY / "results.json", rows)
    save(STUDY / "summary.json", summarize(rows))
    with (STUDY / "results.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:
            w.writerow(
                {k: ("|".join(v) if isinstance(v, list) else v) for k, v in row.items()}
            )
    archive = ROOT.parent / "IS864-results.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(STUDY.rglob("*")):
            if f.is_file() and f.suffix in (".csv", ".txt", ".json"):
                z.write(f, f.relative_to(RUN))
        z.write(STATUS, STATUS.name)


if __name__ == "__main__":
    run()
    print("M3 COMPLETE | 120 records | upload IS864-results.zip")
