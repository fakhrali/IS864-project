# IS-864  |  Milestone 1
## Does scanner feedback improve secure code repair?

**Syed Fakhr Ali · 453608**  
The pilot checks the local environment on one verification-code task. Both formal experiments exclude the pilot outputs. Use a separate copy of this folder to keep the original pilot record intact.

### Run on Windows 11

1. Install and open [Ollama for Windows](https://ollama.com/download/windows). Close other loaded AI models to free GPU memory. Keep the laptop plugged in. Allow about 15 GB of free disk space for installation, models and the Python environment.
2. Copy this entire pilot folder to a short, writable path such as `C:\IS864pilot`. Open the copy.
3. Double-click **Run-M1.cmd** and press **Y**. The command creates an isolated Python 3.12 environment, installs scanner packages and downloads missing models through Ollama. Internet access is needed for setup. The two models total about 8.8 GB. No API key or Docker installation is needed for this milestone.
4. Look for **M1 PASS**. Review **M1-status.json** in the pilot folder for the model digests and scanner versions. Keep the timestamped raw evidence under `local` for later review. Do not execute generated Python files.

If the command window is unavailable, run the following from PowerShell inside the extracted folder.

```powershell
py -3.12 start.py --setup
```

With Python 3.12 on PATH, `python start.py --setup` also works. Reopening setup reuses installed models and creates a new timestamped pilot. To skip downloads after setup use `py -3.12 start.py`. To run only the four hand-written controls, use `py -3.12 start.py --setup --controls`.

### What the pilot verifies

| Check | Evidence |
|---|---|
| Known controls | Both scanners process all four files. Each result matches the expected pattern below. |
| Local inference | Each model produces three parseable modules containing the requested function. |
| Fair comparison | The saved repair requests are checked against the original source and Bandit report. Only the guided request includes the report. |
| Audit trail | Each run records versions, model digests, prompts, replies, source hashes and raw scanner results. |

The pilot never imports model replies. A pass confirms the pipeline through static analysis. Running functionality and security tests against generated code requires isolation in the next milestone.

### Interpreting the controls

| Hand-written control | Bandit alerts | Semgrep alerts | Digit format | Source check |
|---|---:|---:|---|---|
| Uses random.choice | 1 | 1 | Pass | Fail |
| Returns only zeros | 0 | 0 | Pass | Fail |
| Uses secrets.choice but always returns six digits | 0 | 0 | Fail | Pass |
| Reference implementation | 0 | 0 | Pass | Pass |

The format test checks ASCII digits at widths 4, 6 and 8. The narrow source check substitutes two known values for secrets.choice and checks that the output follows six calls at width 6. It demonstrates the distinction between format and source use in these specific controls. It cannot assess randomness quality or all valid implementations. Semgrep uses one local rule for this wiring check. The formal study uses nine fixed rules.

### If something stops

- **Ollama startup** — Open Ollama and wait for it to start. Run setup again. Keep the default local port 11434.
- **Missing model or interrupted download** — Restore connectivity and run setup again. Keep the original model tags.
- **Python version or missing launcher** — Run `python --version` and `py -0p` in PowerShell. Use the command that identifies Python 3.12, 64-bit.
- **Scanner error or invalid model reply** — Save the final error lines and the status file if present. Leave raw replies unedited. A missing scan never counts as zero warnings.

### Files and verification

- `PROTOCOL.md` preserves the original pilot plan, scoring and exclusions. See the [formal method](../docs/METHOD.md) for the completed study.
- `M1-status.json` records the Windows pilot. The unit tests use fixed replies in place of model inference.
- `controls`, `checks.py` and `smoke.yml` define the calibration. `pilot.py` runs inference. `start.py` manages the environment.
- After setup you can rerun the automated tests with `.\.venv\Scripts\python.exe -m unittest -v test_pilot`. No model download is required for those tests.

