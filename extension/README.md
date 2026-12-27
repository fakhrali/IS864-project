# IS-864 · Bandit feedback and repair quality

## Read the saved evidence

The [published tables](../results/extension) summarize the follow-up runs. Download both named ZIPs from [release v1.0](https://github.com/fakhrali/IS864-project/releases/tag/v1.0) or use the copies in the LMS source package. To verify the results offline, follow [the three commands in the main README](../README.md#check-the-two-original-archives). Keep the archives unchanged.

To inspect the original HTML report, extract a separate copy of `IS864-Extension-Results.zip` and open `run/Results.html`. To regenerate the HTML and tables, copy only its `run/` directory into a separate working copy of `extension/` and run `py -3.12 analysis.py` there.

## Repeat Experiment 2 on Windows

1. Use a fresh copy of `extension/` without a previous `run/` directory. Place the original `IS864-results.zip` from v1.0 beside `Run-Extension.cmd`. The runner checks the archive hash before inference.
2. Start Ollama and Docker Desktop in Linux container mode. Follow the [Docker image and model instructions](../README.md#repeat-the-experiment). The extension requires the original image ID and model digests. A fresh Experiment 1 run is unnecessary.
3. Double-click `Run-Extension.cmd` once. The launcher uses Python 3.12 to install the pinned scanners in a local virtual environment. Ollama handles inference locally. The restricted Docker runner executes candidate code.
4. Keep the new `IS864-Extension-Results.zip` separate from the published archive. Open `run/Results.html` to inspect the results.

If interrupted, run the same launcher in the same folder. It validates cached requests and reuses saved replies. It rechecks controls and scans. If an environment check stops the run, keep the files and capture the error. An unfinished API call without a saved reply may have to be repeated. Do not edit prompts, tests, responses or the run folder. Do not open multiple launchers.

## Scope and sequence

The evidence directory records the initial audit and rescoring. IS864-results.zip is the unchanged first run. The original tests, parser, message builder, scanners and execution worker are in study. The extension writes only to its own run directory and output archive.

- Six T03 v2 requests measure the one wording clarification in a separate baseline, self-review and guided run for each model. Each model reviews its own v2 baseline. Original Experiment 1 scores remain intact.
- The second experiment starts only after Docker and Bandit verify the eligibility of all 12 weak programs. The two repair prompts use identical starting code. The guided arm includes Bandit feedback. No generated baseline is substituted.
- The main comparison has 48 requests at temperature 0. The repeat comparison has 240 requests, with the same five distinct seeds across models and conditions at temperature 0.2. See design.json for all decisions. The main outcome is a joint pass on an attempted repair. Scanner clearance is a separate classification. Unavailable tests or scans never count as scanner-only successes.
- Results.html, attempts.csv, outcomes.csv, task-means.csv and records.json cover the analyses. Each row points to the original saved request, response, extracted text and test observations. Scanner outputs are stored at batch level. The results archive also includes a SHA-256 inventory. Regenerate tables after a complete run with py -3.12 analysis.py in this folder.

## Independent evidence replay

The evidence subfolder already contains these results. For a new replay, place the unchanged v1.0 `IS864-results.zip` beside `rescore.py`. No replay is needed on Windows. For an independent Linux replay in a separate copy use CPython 3.12, Bash, util-linux, Bubblewrap and enabled unprivileged user namespaces. Install defusedxml 0.7.1 into an otherwise empty xmlpkg subfolder using python -m pip install --target xmlpkg defusedxml==0.7.1. Run python rescore.py from the extracted directory. Run controls.py using a Python environment with the pinned scanners. The shell helper expects the python command to resolve to the base runtime. The XML package is mounted only for the two XML replays. The weak and format replays use the standard library alone. Replays use the same test worker in isolated namespaces, a different container runtime from the original Docker run.

Use python -m unittest test_analysis for offline checks.
