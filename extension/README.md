# IS-864 · Bandit feedback and repair quality

## Read the saved evidence

The measured extension results are under ../results/extension in the repository. The separate IS864-Extension-Results.zip contains the full Windows run and run/Results.html. Extract that archive separately for inspection. For offline regeneration of the original HTML and tables, copy just its run directory into a working copy of this folder and use Python 3.12 to run analysis.py. The report combines the two studies and provides the interpretation.

## Reproduce the experiment on the original Legion

Use a fresh copy of the extension directory. Copy IS864-results.zip into it before launching. The archived experiment is already complete. A new run is optional and should stay separate from the recorded data.

1. Copy the complete folder to a short local path, for example C:\IS864ext. Leave the first experiment and its environment in place.
2. Open Docker Desktop in Linux container mode and start Ollama. Use the original models and Docker image. Keep the laptop awake and connected to power.
3. Double-click Run-Extension.cmd once. The first launch uses Python 3.12 to install the pinned scanners in a private environment. Only local Ollama handles inference. Candidate execution uses the existing restricted Docker runner.
4. When it finishes, retain IS864-Extension-Results.zip as the new run. Open run/Results.html to inspect the generated section locally. Do not send the Python environment.

If interrupted, run the same launcher in the same folder. It validates cached requests and reuses saved replies. It rechecks controls and scans. If an environment check stops the run, keep the files and capture the error. An unfinished API call without a saved reply may have to be repeated. Do not edit prompts, tests, responses or the run folder. Do not open multiple launchers.

## Scope and sequence

The evidence directory records the initial audit and rescoring. IS864-results.zip is the unchanged first run. The original tests, parser, message builder, scanners and execution worker are in study. The extension writes only to its own run directory and output archive.

- Six T03 v2 requests measure the one wording clarification in a separate baseline, self-review and guided run for each model. Each model reviews its own v2 baseline. Original Experiment 1 scores remain intact.
- The second experiment starts only after Docker and Bandit verify the eligibility of all 12 weak programs. The two repair prompts use identical starting code. The guided arm includes Bandit feedback. No generated baseline is substituted.
- The main comparison has 48 requests at temperature 0. The repeat comparison has 240 requests, with the same five distinct seeds across models and conditions at temperature 0.2. See design.json for all decisions. The main outcome is a joint pass on an attempted repair. Scanner clearance is a separate classification. Unavailable tests or scans never count as scanner-only successes.
- Results.html, attempts.csv, outcomes.csv, task-means.csv and records.json cover the analyses. Each row points to the original saved request, response, extracted text and test observations. Scanner outputs are stored at batch level. The results archive also includes a SHA-256 inventory. Regenerate tables after a complete run with py -3.12 analysis.py in this folder. Do not use the earlier Experiment 1 report as the final submission.

## Independent evidence replay

The evidence subfolder already contains these results. No replay is needed on Windows. For an independent Linux replay in a separate copy use CPython 3.12, Bash, util-linux, Bubblewrap and enabled unprivileged user namespaces. Install defusedxml 0.7.1 into an otherwise empty xmlpkg subfolder using python -m pip install --target xmlpkg defusedxml==0.7.1. Run python rescore.py from the extracted directory. Run controls.py using a Python environment with the pinned scanners. The shell helper expects the python command to resolve to the base runtime. The XML package is mounted only for the two XML replays. The weak and format replays use the standard library alone. Replays use the same test worker in isolated namespaces, a different container runtime from the original Docker run.

Use python -m unittest test_analysis for offline checks.
