"""Replay saved programs in isolated Linux namespaces. Requires bash, util-linux and bwrap."""

import ast
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
sys.path.insert(0, str(root / "study"))
import benchmark as b
from experiment import read

plan = read(root / "design.json")
archive = root / "IS864-results.zip"
assert (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    == read(root / "results/audit.json")["zip_sha256"]
)
assert b.lock() == read(root / "results/audit.json")["manifest"]["files"]


def lenient(text, name):
    for n, block in enumerate(
        re.findall(
            r"```(?:python3?|py)?[ \t]*\r?\n(.*?)```", text, re.IGNORECASE | re.DOTALL
        ),
        1,
    ):
        block = block.strip() + "\n"
        try:
            tree = ast.parse(block)
        except (SyntaxError, ValueError):
            continue
        if any(isinstance(f, ast.FunctionDef) and f.name == name for f in tree.body):
            return n, block
    return None, None


def run(t, code, xml):
    pre = (
        'import sys;sys.path.insert(0,"/xml");import defusedxml;assert defusedxml.__version__=="0.7.1"\n'
        if xml
        else ""
    )
    vals = json.loads(
        subprocess.check_output(
            [
                "bash",
                "ns.sh",
                "xml" if xml else "plain",
                pre + (root / "study/worker.py").read_text(),
            ],
            input=json.dumps(b.request(t, code)).encode(),
            timeout=15,
        )
    )
    return dict(observations=vals, **b.grade(t, vals))


if __name__ == "__main__":
    z = zipfile.ZipFile(archive)
    records = json.loads(z.read("formal/results.json"))
    observed = []
    for r in records:
        m, i, c = r["model"], r["task"], r["condition"]
        prefix = f"formal/{m}/{i}/{c}/"
        t = next(t for t in b.TASKS if t["id"] == i)
        is_xml = m == "qwen" and i in ("T07", "T08") and c == "guided"
        if not is_xml and r["state"] != "format_error":
            continue
        if m == "deepseek" and i == "T08":
            continue
        text = z.read(prefix + "candidate.txt").decode()
        assert b.sha(text) == r["source_sha256"]
        if is_xml:
            number, code = None, text
        else:
            raw = json.loads(z.read(prefix + "response.json"))["message"]["content"]
            number, code = lenient(raw, t["signature"].split("(")[0])
        assert code is not None
        outcome = run(t, code, is_xml)
        observed.append(
            dict(
                model=m,
                task=i,
                condition=c,
                block=number,
                source_sha256=b.sha(code),
                original_sha256=r["source_sha256"],
                mode="defusedxml-0.7.1" if is_xml else "first eligible block",
                **outcome,
            )
        )
    assert len(observed) == 4
    b.save(
        root / "evidence/rescore.json",
        {
            "python": platform.python_version(),
            "runtime": "Bubblewrap container with isolated user, network, PID, IPC, mount and UTS namespaces. UID 65534. Read-only root. No candidate changes.",
            "plan": b.sha((root / "design.json").read_text()),
            "rows": observed,
        },
    )
    print(json.dumps(observed, indent=2))
