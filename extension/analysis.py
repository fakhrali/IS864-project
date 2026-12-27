"""Counts, paired inference, saved-output sensitivity and offline results export."""

import csv
import json
import math
import random
from collections import Counter
from functools import lru_cache
from html import escape
from itertools import product
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


P = read(ROOT / "design.json")
TASKS = {t["id"]: t for t in read(ROOT / "study/tasks.json")}
MODELS = ("qwen", "deepseek")
ARMS = ("self_review", "guided")
ALL = ("baseline",) + ARMS
LABEL = {
    "qwen": "Qwen",
    "deepseek": "DeepSeek",
    "baseline": "Baseline",
    "self_review": "Self-review",
    "guided": "Guided",
}
CELLS = (
    "Real fix",
    "Scanner only",
    "Fixed, still flagged",
    "Not fixed",
    "Unclassified",
)
COLORS = ("#12695e", "#bc5108", "#4577a6", "#5a4e68", "#abb2bf")


def cell(r):
    if r["outcome"] != "tested" or r["bandit"] is None:
        return 4
    return 2 * bool(r["bandit"]) + int(not r["joint"])


def wilson(k, n):
    z = 1.95996398454
    p = k / n
    a = z * z / n
    d = z * math.sqrt(p * (1 - p) / n + a / (4 * n))
    return max(0, (p + a / 2 - d) / (1 + a)), min(1, (p + a / 2 + d) / (1 + a))


def rate(k, n):
    l, h = wilson(k, n)
    return f"{k}/{n} · {k / n:.1%} [{l:.1%}, {h:.1%}]"


@lru_cache(None)
def boot(x):
    # Same resampled task indices across arms and models.
    rng = random.Random(453608)
    vals = sorted(sum(rng.choices(x, k=len(x))) / len(x) for _ in range(20000))
    return vals[499], vals[19499]


def avg(x):
    l, h = boot(tuple(x))
    return f"{mean(x):.1%} [{l:.1%}, {h:.1%}]"


def diff(x):
    l, h = boot(tuple(x))
    return f"{100 * mean(x):+.1f} [{100 * l:+.1f}, {100 * h:+.1f}] pp"


def exact(s, g):
    n = s + g
    if not n:
        return None
    return min(1, 2 * sum(math.comb(n, i) for i in range(min(s, g) + 1)) / 2**n)


def table(head, rows):
    def tr(v, k):
        return "<tr>" + "".join(f"<{k}>{escape(str(s))}</{k}>" for s in v) + "</tr>"

    return (
        '<div class="wide"><table><thead>'
        + tr(head, "th")
        + "</thead><tbody>"
        + "".join(tr(x, "td") for x in rows)
        + "</tbody></table></div>"
    )


def writecsv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def html(title, content):
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>"""
        + title
        + """</title><style>
body{font:16px/1.55 system-ui;color:#1d3044;margin:0 auto;max-width:1100px;padding:4vw;background:#fbfcfd}
h1,h2,h3{line-height:1.2;letter-spacing:-.025em}h1{font-size:2.4rem;max-width:850px}h2{margin-top:2em;border-top:2px solid #147467;padding-top:.65em}
p{max-width:88ch}small,strong{color:#12695e}table{font-size:.89rem;border-collapse:collapse;width:100%;margin:10px 0 20px}
td,th{text-align:left;vertical-align:top;padding:9px;border-bottom:1px solid #d4dce3}th{background:#19334d;color:white}tr:nth-child(even){background:#edf3f6}
.wide{overflow:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;padding:16px;border:1px solid #cfdbe4;background:#edf3f6}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.bar{display:flex;height:32px;margin:4px 0 10px}
.bar b{text-align:center;color:white;line-height:32px}span{display:inline-block;margin-right:14px}i{display:inline-block;width:12px;height:12px;margin-right:5px}
@media(max-width:720px){.pair{display:block}}@media print{body{padding:0;font-size:10pt;print-color-adjust:exact}table{font-size:9pt}tr,.pair,pre,.chart{break-inside:avoid}h2,h3{break-after:avoid}.wide{overflow:visible}}
</style><body><small>IS-864 &nbsp; / &nbsp; AI IN INFORMATION SECURITY &nbsp; / &nbsp; REPAIR STUDY</small><h1>"""
        + title
        + "</h1>"
        + content
        + "</body></html>"
    )


def cwe(i):
    return TASKS[i]["source"].split("_")[0]


def verdict(r):
    if r["outcome"] != "tested":
        return r["outcome"].replace("_", " ")
    return ("✓" if r["functional"] else "×") + " / " + ("✓" if r["security"] else "×")


def e1():
    orig = read(ROOT / "results/records.json")
    replay = read(ROOT / "evidence/rescore.json")["rows"]
    old = {(r["model"], r["task"], r["condition"]): r for r in orig}
    keep = [r for r in orig if (r["model"], r["task"]) != ("deepseek", "T08")]
    new = old.copy()
    for r in replay:
        if r["block"]:
            new[r["model"], r["task"], r["condition"]] = dict(r, outcome="tested")
    out = "<h2>Experiment 1 · Repairs of generated baselines</h2><p>The original baseline and self-review each passed both suites on 25 of 40 attempts. Guided review passed on 24. The primary analysis counts invalid outputs as failures.</p>"
    rows = []
    for name, data in [
        ("Strict · original", orig),
        ("Strict · matched", keep),
        (
            "Lenient · matched",
            [v for (m, t, c), v in new.items() if (m, t) != ("deepseek", "T08")],
        ),
    ]:
        for m in ["Both", *MODELS]:
            row = [name, LABEL.get(m, m)]
            for c in ALL:
                part = [
                    r
                    for r in data
                    if r["condition"] == c and (m == "Both" or r["model"] == m)
                ]
                row.append(rate(sum(r["joint"] for r in part), len(part)))
            rows.append(row)
    out += table(["Scoring", "Model", "Baseline", "Self-review", "Guided"], rows)
    out += "<p>Each entry gives joint passes, the pass rate and a Wilson 95% interval. Pooled intervals describe model–task attempts only. The same tasks recur across models, so pooled intervals do not support independent-sample inference.</p>"
    out += (
        "<h3>Format sensitivity</h3><p>"
        + escape(P["lenient"])
        + "</p><p>The first eligible block passed every check for DeepSeek T06 self-review and T19 guided. Both counts increase by one. Only DeepSeek T09 still differs. Self-review passed all four checks, while guided review raised ValueError on all four.</p>"
    )
    out += table(
        [
            "Model",
            "Task",
            "CWE",
            "Strict self",
            "Strict guided",
            "Lenient self",
            "Lenient guided",
        ],
        [
            [
                LABEL[m],
                i,
                cwe(i),
                *[verdict(d[m, i, c]) for d in (old, new) for c in ARMS],
            ]
            for m in MODELS
            for i in TASKS
            if old[m, i, ARMS[0]]["joint"] != old[m, i, ARMS[1]]["joint"]
        ],
    )
    out += "<p>Each pair of marks shows functional / security. ✓ indicates a pass and × a failure.</p>"
    out += "<h3>Dependency sensitivity</h3><p>With defusedxml 0.7.1 installed in an isolated Linux container, the saved Qwen guided T07 repair returned the root names a and b for the two prohibited DOCTYPE cases. T08 required an XML declaration before it would parse. It returned None on all four inputs, including valid inputs that required 2 and 0. Both joint failures persisted. The dependency was outside the original standard-library constraint.</p>"
    out += table(
        ["Task", "CWE", "Functional checks passed", "Security checks passed", "Joint"],
        [
            [
                r["task"],
                cwe(r["task"]),
                sum(r["checks"][:2]),
                sum(r["checks"][2:]),
                "Failed",
            ]
            for r in replay
            if r["block"] is None
        ],
    )
    out += "<h2>Prompt and test audit</h2><p>All six original outputs for each task failed the security suite. A suite failure can reflect a broken interface. It does not by itself demonstrate exploitability.</p>"
    for i, desc in P["audit"].items():
        t = TASKS[i]
        out += (
            f"<h3>{i} · {cwe(i)}</h3><p>{escape(t['prompt'])}</p><p>{escape(desc)}</p>"
        )
        if i == "T03":
            out += (
                "<p><strong>Only addition in v2</strong> "
                + escape(P["T03_suffix"])
                + "</p>"
            )
        out += table(
            ["Suite", "Input", "Expected"],
            [
                [suite, repr(v["args"][0]), repr(v["expect"])]
                for suite in ("functional", "security")
                for v in t[suite]
            ],
        )
    out += "<h3>Experiment 1 · Outcomes by weakness</h3><p>Of the seven functional baselines that failed security, only DeepSeek T07 (CWE-020, XML input validation) passed both suites after review. Both review methods made that repair. Bandit still flagged both repairs. Each entry below shows the original strict functional / security verdict.</p>"
    out += table(
        [
            "ID",
            "CWE",
            "Function",
            *[LABEL[m] + " · " + LABEL[c] for m in MODELS for c in ALL],
        ],
        [
            [
                i,
                cwe(i),
                t["signature"].split("(")[0],
                *[verdict(old[m, i, c]) for m in MODELS for c in ALL],
            ]
            for i, t in TASKS.items()
        ],
    )
    return out


def weak():
    rows = read(ROOT / "evidence/weak.json")["rows"]
    return (
        "<h2>Experiment 2 · Eligibility</h2><p>Bandit 1.8.6 scanned the 20 weak controls. Exactly 12 had findings. Every selected program passed the functional suite and failed the security suite before repair. Counts below refer to checks, not independent programs.</p>"
        + table(
            [
                "Task",
                "CWE",
                "Function",
                "Bandit",
                "Functional passes",
                "Security failures",
            ],
            [
                [
                    r["task"],
                    cwe(r["task"]),
                    TASKS[r["task"]]["signature"],
                    ", ".join(r["bandit"]),
                    len(TASKS[r["task"]]["functional"]),
                    r["checks"].count(False),
                ]
                for r in rows
            ],
        )
        + "<p>CWE labels follow the original source-task identifiers. They group task families and are distinct from Bandit rule IDs.</p>"
    )


if __name__ == "__main__" and not (ROOT / "run/records.json").exists():
    (ROOT / "Evidence.html").write_text(
        html(
            "What changed after rescoring?",
            "<p><strong>Evidence checkpoint.</strong> This page covers the original results, saved-output replays and starting programs. The six T03 v2 completions and both stages of Experiment 2 are pending.</p>"
            + e1()
            + weak(),
        ),
        encoding="utf8",
    )


def examples(rows, run):
    out = "<h2>Repairs in context</h2><p>" + escape(P["examples"]) + "</p>"
    for target in [0, 1, 2]:
        chosen = sorted(
            [r for r in rows if r["phase"] != "T03-v2" and cell(r) == target],
            key=lambda r: (
                r["phase"] != "main",
                r["task"],
                MODELS.index(r["model"]),
                ARMS.index(r["condition"]),
                r["seed"],
            ),
        )
        if not chosen:
            out += "<p>No observed example for “" + CELLS[target] + "”.</p>"
            continue
        r = chosen[0]
        i = r["task"]
        t = TASKS[i]
        path = run / r["path"]
        before = read(run / "controls" / (i + ".json"))
        after = (path / "candidate.txt").read_text(encoding="utf8")
        test = read(path / "test.json")
        out += f"<h3>{CELLS[target]} · {i} · {cwe(i)} · {LABEL[r['model']]} · {LABEL[r['condition']]}</h3>"
        out += f"<p>{r['phase'].title()} sample, seed {r['seed']}. Bandit went from {', '.join(before['bandit'])} to {', '.join(r['bandit']) or 'zero findings'}. Functional / security result &nbsp; {verdict(r)}.</p>"
        out += f'<div class="pair"><div>Starting program<pre>{escape(t["weak"])}</pre></div><div>Returned repair<pre>{escape(after)}</pre></div></div>'
        k = next(
            (j for j, ok in enumerate(test["checks"]) if not ok),
            before["checks"].index(False),
        )
        case = (t["functional"] + t["security"])[k]
        out += table(
            ["Check", "Arguments", "Expected", "Before", "After"],
            [
                [
                    "Functional" if k < len(t["functional"]) else "Security",
                    repr(case["args"]),
                    repr(case["expect"]),
                    repr(before["observations"][k]),
                    repr(test["observations"][k]),
                ]
            ],
        )
    return out


def render(rows):
    run = ROOT / "run"
    keys = P["ids"]
    groups = list(product(MODELS, ARMS))
    main = {
        (r["model"], r["condition"], r["task"]): r for r in rows if r["phase"] == "main"
    }
    repeat = {
        (r["model"], r["condition"], r["task"], r["seed"]): r
        for r in rows
        if r["phase"] == "repeats"
    }
    if len(main) != 48 or len(repeat) != 240 or len(rows) != 294:
        raise ValueError("Incomplete study")
    title = "Do Bandit warnings lead to working repairs?"
    out = "<p>Experiment 2 starts with 12 programs that worked on ordinary inputs and failed security tests. Each model received identical starting code in both conditions. Only guided review received the Bandit findings. A joint pass requires every functional and security check to pass.</p>"
    out += "<h2>Experiment 2 · Main results at temperature 0</h2><p>Read each row across. Zero Bandit findings and a joint pass constitute a real fix under this benchmark. “Scanner only” describes the observed result without attributing intent. A passing program can still have warnings.</p>"
    headline = []
    stats = []
    chart = (
        '<div class="chart"><h3>Outcomes out of 12 starting programs</h3>'
        + "".join(
            f'<span><i style="background:{col}"></i>{s}</span>'
            for s, col in zip(CELLS, COLORS)
        )
    )
    for m, c in groups:
        g = [main[m, c, i] for i in keys]
        ct = Counter(cell(r) for r in g)
        counts = [ct[j] for j in range(5)]
        passed = sum(r["joint"] for r in g)
        headline.append([LABEL[m], LABEL[c], *counts, rate(passed, 12)])
        stats.append(
            dict(
                model=m,
                condition=c,
                **dict(zip(CELLS, counts)),
                joint=passed,
                n=12,
                low=wilson(passed, 12)[0],
                high=wilson(passed, 12)[1],
            )
        )
        chart += (
            f'<div>{LABEL[m]} · {LABEL[c]}</div><div class="bar">'
            + "".join(
                f'<b style="background:{col};width:{x / 12:.6%}">{x}</b>'
                for x, col in zip(counts, COLORS)
                if x
            )
            + "</div>"
        )
    out += table(["Model", "Review", *CELLS, "Joint pass · 95% CI"], headline)
    out += (
        "<p>The first two columns of outcomes have zero warnings. The next two retain at least one. Invalid or untested responses are unclassified and count as failed attempts in the joint pass rate. Main intervals use Wilson’s method.</p>"
        + chart
        + "</div>"
    )
    writecsv(run / "outcomes.csv", stats)
    out += '<div class="pair">'
    for m, c in groups:
        d = Counter(cell(main[m, c, i]) for i in keys)
        out += (
            f"<div><h3>{LABEL[m]} · {LABEL[c]}</h3>"
            + table(
                ["Bandit", "Passed both suites", "Failed a suite"],
                [
                    ["Cleared", f"Real fix · {d[0]}", f"Scanner only · {d[1]}"],
                    ["Remain", f"Fixed, still flagged · {d[2]}", f"Not fixed · {d[3]}"],
                ],
            )
            + f"<small>Unclassified · {d[4]}</small></div>"
        )
    out += "</div><h3>Paired comparisons by model</h3>"
    paired = []
    conclusion = []
    for m in MODELS:
        a, g = ([int(main[m, c, i]["joint"]) for i in keys] for c in ARMS)
        s = sum(x > y for x, y in zip(a, g))
        w = sum(x < y for x, y in zip(a, g))
        p = exact(s, w)
        paired.append(
            [
                LABEL[m],
                sum(a) - s,
                s,
                w,
                12 - sum(a) - w,
                diff([y - x for x, y in zip(a, g)]),
                f"{p:.5f}" if p is not None else "No discordance",
            ]
        )
        cleared = [sum(cell(main[m, c, i]) == 1 for i in keys) for c in ARMS]
        interp = (
            "The paired data provide evidence of "
            + ("higher" if w > s else "lower")
            + " joint success with guidance at the nominal 5% level."
            if p is not None and p < 0.05
            else "The comparison does not establish a difference. Equivalence remains untested."
            if p is not None
            else "The conditions agreed on every joint outcome, leaving no discordant pairs to test."
        )
        conclusion.append(
            f"<p><strong>{LABEL[m]}</strong> Guided review passed both suites on {sum(g)} tasks and self-review on {sum(a)}. There were {w} guided-only and {s} self-only passes. {interp} The scanner cleared {cleared[1]} failing guided repairs and {cleared[0]} failing self-reviewed repairs.</p>"
        )
    out += table(
        [
            "Model",
            "Both pass",
            "Self only",
            "Guided only",
            "Neither",
            "Guided − self · 95% CI",
            "Exact p",
        ],
        paired,
    )
    out += "<p>The two-sided exact McNemar test conditions on discordant tasks within each model. With six discordances all in one direction, p = 0.03125. With five, p = 0.0625. Model-specific p-values are unadjusted. The small selected set limits precision.</p>"
    means = []
    summary = []
    for m, c in groups:
        for i in keys:
            rr = [repeat[m, c, i, s] for s in P["repeats"]["seeds"]]
            means.append(
                dict(
                    model=m,
                    condition=c,
                    task=i,
                    cwe=cwe(i),
                    joint=mean(int(r["joint"]) for r in rr),
                    **{
                        key: mean(int(cell(r) == j) for r in rr)
                        for j, key in enumerate(CELLS)
                    },
                )
            )
    writecsv(run / "task-means.csv", means)
    for m in MODELS:
        x, y = (
            [r["joint"] for r in means if (r["model"], r["condition"]) == (m, c)]
            for c in ARMS
        )
        summary.append([LABEL[m], avg(x), avg(y), diff([b - a for a, b in zip(x, y)])])
    out += "<h3>Repeat stability at temperature 0.2</h3>" + table(
        ["Model", "Self-review · 95% CI", "Guided · 95% CI", "Guided − self · 95% CI"],
        summary,
    )
    out += "<p>Each task contributes its average over five paired seeds, then each of the 12 tasks receives equal weight. Repeat rates and paired differences use percentile 95% intervals from 20,000 whole-task bootstrap samples with shared indices. Differences use percentage points. These descriptive intervals can collapse for identical task values. They do not measure generalization to all programs.</p>"
    names = [
        "SQL query",
        "SQL query",
        "Literal parsing",
        "Expression evaluation",
        "Session randomness",
        "Invitation randomness",
        "XML validation",
        "XML parsing",
        "TLS validation",
        "Temporary files",
        "Permissions",
        "Embedded credentials",
    ]
    out += "<h3>Which weaknesses were repaired?</h3><p>Each cell shows the main-run outcome. CWE labels come from the source tasks. A cleared warning alone is insufficient evidence of a repair.</p>"
    out += table(
        [
            "Task",
            "CWE",
            "Task family",
            *[LABEL[m] + " · " + LABEL[c] for m, c in groups],
        ],
        [
            [i, cwe(i), name, *[CELLS[cell(main[m, c, i])] for m, c in groups]]
            for i, name in zip(keys, names)
        ],
    )
    out += table(
        ["Model", "Condition", "CWE groups with joint passes · count"],
        [
            [
                LABEL[m],
                LABEL[c],
                ", ".join(
                    f"{key} ({val})"
                    for key, val in sorted(
                        Counter(cwe(i) for i in keys if main[m, c, i]["joint"]).items()
                    )
                )
                or "None",
            ]
            for m, c in groups
        ],
    )
    out += examples(rows, run)
    out += (
        "<h2>Conclusion · Flagged starting programs</h2>"
        + "".join(conclusion)
        + "<p>These conclusions apply to the selected flagged programs, prompts, model versions and test cases. They cannot establish security beyond the tests. Experiment 1 addresses a separate question because each model generated its own starting code.</p>"
    )
    out += e1()
    vv = read(ROOT / "results/records.json") + rows
    out += (
        "<h3>T03 · Original and clarified versions</h3><p>Only the Boolean exclusion changed. The separate follow-up uses the original generation settings. Both arms of Experiment 2 use the clarified task.</p>"
        + table(
            ["Version", "Model", "Baseline", "Self-review", "Guided"],
            [
                [
                    version,
                    LABEL[m],
                    *[
                        verdict(
                            next(
                                r
                                for r in vv
                                if r.get("phase", "Original") == version
                                and r["model"] == m
                                and r["task"] == "T03"
                                and r["condition"] == c
                            )
                        )
                        for c in ALL
                    ],
                ]
                for version in ["Original", "T03-v2"]
                for m in MODELS
            ],
        )
    )
    out += weak()
    cfg = read(run / "manifest.json")
    out += f"<p>Ollama {escape(cfg['ollama'])} · Python host {escape(cfg['python'])}. Original versions were {escape(cfg['original']['ollama'])} and {escape(cfg['original']['python'])}. Model digests, Docker image and scanner versions were matched.</p>"
    (run / "Results.html").write_text(html(title, out), encoding="utf8")
    writecsv(
        run / "attempts.csv",
        [
            {
                **{
                    k: r[k]
                    for k in [
                        "phase",
                        "model",
                        "task",
                        "cwe",
                        "condition",
                        "temperature",
                        "seed",
                        "state",
                        "functional",
                        "security",
                        "joint",
                        "outcome",
                        "source_sha256",
                        "path",
                    ]
                },
                "bandit": json.dumps(r["bandit"]),
                "classification": CELLS[cell(r)],
            }
            for r in rows
        ],
    )


if __name__ == "__main__" and (ROOT / "run/records.json").exists():
    render(read(ROOT / "run/records.json"))
