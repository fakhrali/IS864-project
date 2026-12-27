# Does Bandit feedback improve LLM code repair?

**IS-864 · AI in Information Security · Syed Fakhr Ali**

## Main result from Experiment 2

Both models reviewed the same 12 working, Bandit-flagged Python programs with known security failures. Each attempt had to pass the entire functional and targeted security suite. A real fix in this table also cleared all Bandit warnings. “Scanner only” means at least one suite failed after the warnings cleared.

| Model and review | Real fix | Scanner only | Pass, still flagged | Fail, still flagged | Joint pass with Wilson 95% interval |
|---|---:|---:|---:|---:|---:|
| Qwen self-review | 8 | 2 | 0 | 2 | 8/12 · 66.7% [39.1%, 86.2%] |
| Qwen guided | 8 | 4 | 0 | 0 | 8/12 · 66.7% [39.1%, 86.2%] |
| DeepSeek self-review | 9 | 1 | 0 | 2 | 9/12 · 75.0% [46.8%, 91.1%] |
| DeepSeek guided | 8 | 2 | 0 | 2 | 8/12 · 66.7% [39.1%, 86.2%] |

Qwen had no discordant pairs. Only DeepSeek T04 differed, in favor of self-review (two-sided exact McNemar p = 1). Guidance increased neither model’s observed joint pass rate. The test has little power with this few disagreements. [Condition results and 95% intervals](results/extension/summary.csv) · [Paired comparisons](results/extension/paired.csv) · [CWE and task outcomes](results/extension/tasks.csv)

The 240 repeats use five paired seeds at temperature 0.2. Each task contributes one mean to the model comparison. The guided-minus-self differences were −1.7 percentage points for Qwen and −11.7 for DeepSeek. Paired 95% bootstrap intervals were [−5.0, 0.0] and [−31.7, +6.7] percentage points. [Task means](results/extension/task-means.csv) · [Design and example selection](extension/design.json)

## Check the two original archives

Use Python 3.12 in this repository with both unchanged results archives in its parent directory. These commands require only the standard library. They parse saved text and grade recorded observations without running the candidate programs.

```powershell
py -3.12 analyze.py ..\IS864-results.zip
py -3.12 verify_extension.py ..\IS864-results.zip ..\IS864-Extension-Results.zip
```

The second command verifies 1,524 checksums and reconstructs every follow-up request, candidate, scanner decision and test grade. It also checks the 12 controls, all six T03 v2 requests, 48 main repairs and 240 repeat repairs. It regenerates the tables under [results/extension](results/extension). To repeat the additional static scan, use Python in an environment with the pinned [scanner packages](pilot/requirements.txt) and append `--rescan` to the second command. The verifier expects this completed study and checks the observed absence of newly introduced rule IDs.

The [extension folder](extension) preserves the launcher's own study snapshot, including the original prompt templates, tests and model client. Use a fresh copy to reproduce the run. The recorded first-run archive is separate from the source ZIP. Read [extension instructions](extension/README.md) before rerunning. Raw evidence archives live outside Git and should remain unchanged.

## Additional evidence and sensitivity checks

The saved results contain **2,065 model-output checks** across both experiments and the T03 follow-up. The [case ledger](results/audit/case-observations.csv) gives one row per input, including the expected result, recorded observation and grade. The totals are 607 original checks, 42 for T03 v2, 236 for the second experiment's main run and 1,180 repeats. Pilot, control and sensitivity replays are excluded.

The [scan inventory](results/audit/scan-counts.csv) has one row per scheduled output. A blank scanner count marks an unavailable scan. The [alert ledger](results/audit/alerts.csv) traces 125 reported findings to their source reports. Those are 23 original findings, four on T03 v2, 18 in the second main run and 80 on repeats. Multiple alerts may belong to the same output. A program flagged by both tools contributes to each tool's count. Starting controls are separate. The [prompt archive](results/audit/repair-prompts.jsonl) contains the literal text, model, condition, seed, path and SHA-256 digest for all 372 review messages. Baseline messages remain in the raw archives.

- [Repeat outcome table](results/audit/repeat-outcomes.csv) groups 240 generations by observed test and scanner outcomes. The comparative intervals use paired task means.
- [Excluding T07 and T08](results/audit/exclude-xml.csv) leaves Qwen tied and DeepSeek one task ahead under self-review at temperature zero. The repeat means still favor self-review.
- [Paired XML replays](results/audit/xml-replay.csv) and [all replay observations](results/extension/xml-replay.json) cover 48 saved XML programs in two environments. With defusedxml 0.7.1 installed, functionality recovered in 16 programs. No security or joint verdict changed. This post hoc analysis supplements the original protocol and leaves all primary results intact.
- Self-review already passed eight Qwen tasks and nine DeepSeek tasks. Holding those outcomes fixed, perfect guided results give minimum two-sided exact McNemar p-values of 0.125 and 0.25. The observed design cannot support a statistically significant benefit at the 5% threshold.

After the two verification commands above, run the following offline to rebuild the ledgers and check the saved replay grades.

```powershell
py -3.12 audit_tables.py ..\IS864-results.zip ..\IS864-Extension-Results.zip
```

### Optional XML replay in Linux

Use a separate working copy with Python 3.12, Bash, util-linux, Bubblewrap and unprivileged user namespaces. The shell helper expects the python command to point to the base runtime. Use an empty extension/xmlpkg directory. These commands replay saved code inside isolated containers, check every plain observation against the original Windows Docker record, then regenerate local audit tables. They never call a language model. Keep the original ZIP files intact.

```bash
python -m pip install --target extension/xmlpkg defusedxml==0.7.1
python replay_xml.py ../IS864-Extension-Results.zip
python audit_tables.py ../IS864-results.zip ../IS864-Extension-Results.zip
```

The separate Experiment 1 replay is documented under [extension](extension/README.md). The supplied Results.html inside the raw second archive is the original run-time export. The revised report and ledgers include subsequent sensitivity analyses.

## Experiment 1 and sensitivity analysis

The original baseline passed both suites on 25 of 40 attempts. The original strict scores below include all attempts. The matched strict comparison was 25 versus 24 of 39, excluding the invalid DeepSeek T08 baseline and both reviews. Applying the fixed extraction rule changed the matched scores to 26 versus 25. The two saved Qwen XML repairs still failed a suite with defusedxml installed. [Replay evidence](extension/evidence/rescore.json)

The separate T03 follow-up explicitly excludes Booleans. It changed Qwen's component scores but neither model gained a joint pass. Both new T03 arms in Experiment 2 share the same clarification.

A single security review with Bandit feedback produced 24 joint passes across 40 task/model pairs. Unaided self-review produced 25. Both methods repaired the same one of seven initially functional programs that failed targeted security checks. Only four baselines carried Bandit warnings. This limits conclusions about the effect of specific diagnostics.

| Model | Baseline | Self-review | Guided | Guided minus self |
|---|---:|---:|---:|---:|
| Qwen2.5-Coder 7B | 13/20 | 13/20 | 13/20 | 0 percentage points |
| DeepSeek-Coder 6.7B | 12/20 | 12/20 | 11/20 | −5 percentage points |

Each attempt must pass all functionality and targeted security cases for its task. The denominator includes five format failures across the full set of 120 attempts. [Task matrix](results/task-matrix.csv) · [Per-condition counts](results/scores.csv) · [Paired analysis](results/pairs.csv) · [Changes from baseline](results/transitions.csv)

## Reproduce the published tables without inference

Use Python 3.12 from the source root. The analysis uses the standard library. It reads stored data and never imports or executes candidate modules. It writes the summary tables under `results`. No Ollama, scanner package, Internet connection or Docker installation is necessary for this analysis.

```powershell
py -3.12 analyze.py
```

To check the archived run against the study, supply the original results ZIP that accompanies the project. In this example the ZIP is in the parent folder. Run from an extracted copy so the original evidence remains intact.

```powershell
py -3.12 analyze.py ..\IS864-results.zip
```

The verifier checks the archived study and model identities, controls, request bodies, baseline hashes, scanner coverage, case-level grades, CSV and recorded summary. It uses the original parser to reconstruct the candidate text. It does not rerun the models or tests. The original run produced 607 recorded case observations across 115 testable attempts. Compare the ZIP digest to [the recorded SHA-256](results/audit.json) before replacing any outputs with a new run. The validator checks this particular study design and expects the same M1 model digests.

## Interpreting the files

- **records.json** and **observations.csv** contain one row per output. For unavailable scores consult the outcome column. The JSON distinguishes an empty scan from a missing one.
- **pairs.csv** reports the matched outcomes and the exact two-sided McNemar test per model on all tasks. A blank p-value denotes no discordant pairs or a descriptive subset. The pooled results are descriptive.
- **transitions.csv** counts previously passing suites that failed after review and reports formatting losses separately. A new rule case means at least one newly observed rule ID on either scanner in a comparable pair.
- **task-matrix.csv** provides the three outcomes for each model and task. “Functional only” means the security suite failed. “Security only” means the ordinary behavior failed. “Format” means the program could not enter testing.
- **validation** contains development controls and a simulation log. **pilot** holds the separate Windows feasibility study. Neither contributes observations to the formal sample.
- **docs/CASES.md** traces the principal examples to exact files inside the supplied evidence archive.

## Repeat the experiment

For a fresh run on Windows, install [Ollama](https://ollama.com/download/windows) and the exact model variants below. The formal runner checks their digests against the pilot. Existing installations with these models need no further model downloads.

```powershell
ollama pull qwen2.5-coder:7b-instruct-q4_K_M
ollama pull deepseek-coder:6.7b-instruct-q4_K_M
```

## Windows quick start

1. Extract everything into a fresh, short local path such as `C:\IS864\study-run`. Leave the old pilot folder intact. Use 64-bit Python 3.12 and the Ollama installation and model downloads from M1.
2. Install [Docker Desktop for Windows x86_64](https://docs.docker.com/desktop/setup/install/windows-install/). Use WSL 2 and Linux containers. Restart Windows if requested, then launch Docker Desktop and Ollama. Wait for the Docker engine to be ready. No GitHub login is needed to run the study.
3. Double-click **Run-M2.cmd**. It creates a new project environment, installs the same scanner versions as M1, obtains the Python 3.12 slim image if absent and checks all 60 controls. The success line is `PASS | 60 controls | 45 functional | 60 security cases`. Keep M2-status.json.
4. After that line, double-click **Run-M3.cmd** once. Leave the computer plugged in and awake. Each model runs sequentially. Generated source goes to disposable containers. Do not execute model outputs directly. The job checks file hashes and model identities and resumes from cached replies after an interruption.
5. Wait for `M3 COMPLETE | 120 records`. Keep the raw runs directory. Use **IS864-results.zip** to verify the observations. It includes M2-status.json, model inputs and outputs, scanner records, test observations and tables. It excludes installed packages themselves, models, credentials and Git data.

PowerShell equivalents from the project root are `py -3.12 start.py M2` followed by `py -3.12 start.py M3`. If a command stops, keep the directory intact. Record the last error and stage before retrying. If an error occurs during setup, check `docker info` and `ollama list` first. No fallback executes generated code on the host in the experiment runner.

## Study design

| File | Purpose |
|---|---|
| [Task register](docs/TASKS.md) | Source mapping and boundaries of each behavioral check |
| [Protocol](docs/METHOD.md) | Sample, controlled comparison, exclusions, outcomes and analysis |
| [Task definitions](study/tasks.json) | Original specifications, expected outcomes and calibration programs |
| [Test worker](study/worker.py) | Executes one program per disposable container |
| [Calibration](study/benchmark.py) | Runs both scanners and validates the test suites |
| [Runner](study/experiment.py) | Calls local Ollama, saves paired prompts, tests replies and exports results |
| [Scanner rules](study/rules.yml) | Nine fixed local Semgrep rules |
| [Development evidence](validation/controls.json) | Hand-written controls only, separate from student model results |
| [Pilot](pilot/M1-status.json) | Windows feasibility run, excluded from formal measurements |

The original pilot protocol remains archived in the pilot folder. The formal study uses the method in docs. The development dry run used fixed controls instead of Ollama and Docker with both real scanners. Its output records were discarded. Its unit-test log documents the check. The two launchers are required for the real study on Windows.

The original execution used Ollama 0.40.26, Bandit 1.8.6 and Semgrep 1.182.0. The original package list is in formal/packages.txt inside the separate evidence ZIP. A mutable Docker tag or a model runtime change may alter a repeat. The manifest records the original image ID and digests. Use a fresh folder to start a distinct run. Keep the original archive unchanged. Generated code may be unsafe. Inspect it as text and use the isolated runner for evaluation.
