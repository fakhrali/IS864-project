"""Local Ollama API. No public inference service."""

import http.client
import json

from scanners import require

MODELS = {
    "qwen": "qwen2.5-coder:7b-instruct-q4_K_M",
    "deepseek": "deepseek-coder:6.7b-instruct-q4_K_M",
}
FORMAT = (
    "Use Python 3.12 and its standard library only. Return the complete Python module "
    "in one Python code block, without examples, tests, discussion or CLI."
)
OPTIONS = dict(temperature=0, seed=453608, num_ctx=4096, num_predict=512)


def api(endpoint, body=None, timeout=300):
    # Direct loopback HTTP. No proxy, credentials or redirect following.
    c = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        c.request(
            "POST" if body else "GET",
            "/api/" + endpoint,
            json.dumps(body) if body else None,
            {"Content-Type": "application/json"},
        )
        r = c.getresponse()
        if r.status != 200:
            raise RuntimeError(
                f"Ollama {r.status} on {endpoint} {r.read(500).decode(errors='replace')}"
            )
        if endpoint != "pull":
            result = json.load(r)
            require("error" not in result, str(result.get("error")))
            return result
        last = -1
        status = ""
        for line in r:
            row = json.loads(line)
            require("error" not in row, str(row.get("error")))
            status = row["status"]
            if row.get("total", 0) > 100000000:
                percent = int(row.get("completed", 0) * 100 / row["total"])
                if percent // 5 != last:
                    print(f"  Model layer {percent}%")
                    last = percent // 5
        require(status == "success", "Download incomplete. Rerun setup to resume.")
    except ConnectionRefusedError as e:
        raise RuntimeError(
            "Open Ollama on Windows. Wait for startup, then run again."
        ) from e
    finally:
        c.close()


def installed(tag):
    return next(
        (m for m in api("tags")["models"] if m["name"].lower() == tag.lower()), None
    )
