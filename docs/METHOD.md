# Paired repair protocol

## Research question

For the same initial program and model, does appending Bandit diagnostics to one review request improve the proportion of outputs meeting both the functional contract and targeted security requirements?

## Sample and controls

We use 20 small Python tasks derived at the scenario level from 20 identified SecurityEval records. We replaced framework-dependent or destructive operations with local functions and synthetic data. The contracts and tests are new. This is a study of the adapted tasks, not a score on the original SecurityEval benchmark. The design follows [CWEval, sections III–IV](https://arxiv.org/abs/2501.08200) in separating general behavior from security-specific tests and calibrating with reference and weak implementations. The observation that an additional scanner may measure different changes also motivates a comparison with [feedback-driven security patching](https://www.mdpi.com/2624-800X/5/4/110).

Each task has a working reference, a weaker alternative that meets ordinary requirements, and a deliberately broken function. All three must give the intended outcomes before formal inference. For 20 tasks the 45 ordinary and 60 targeted cases produce 315 checks across calibration controls. Ordinary inputs alone cannot distinguish the weak implementations. Reference success establishes consistency with the tests, not universal safety.

The separate M1 pilot used a digit verification code. Its six replies are excluded. Two formal tasks also concern randomness but have different specifications and tests. The pilot informed the choice of scanner rules, so the study is exploratory.

## Conditions and data collection

Use each installed Q4_K_M model in turn, Qwen2.5-Coder 7B Instruct then DeepSeek-Coder 6.7B Instruct. Match the M1 model digests. A single fresh request uses temperature 0, seed 453608, context limit 4096 and output limit 512. A seed cannot guarantee identical results across software and hardware.

For each model and task, collect one baseline. The two subsequent chat requests use the same baseline text, model, task, format and repair instruction. The guided request appends normalized Bandit diagnostics including rule, line, severity, confidence and message. No warning yields an explicit empty list. An invalid baseline receives an unavailable diagnostic marker. Both requests still use the same recorded text. No prior chat, self-review response, Semgrep findings or tests enter the guided prompt. Fixed order and one attempt per condition limit generalization.

Extract the sole fenced block when present, otherwise use the raw response. Multiple code blocks, empty replies, truncations and invalid Python fail the joint endpoint. Keep original replies. Function absence and call exceptions are recorded through the worker. The scanner runs on parseable candidates only. Record any baseline with unavailable guidance separately from genuine empty reports. The planned inventory is 40 task/model pairs and 120 records.

Bandit 1.8.6 runs with inline suppression ignored. Semgrep 1.182.0 uses nine project-authored rules with suppression disabled. The second scanner covers selected patterns and shares some of Bandit's blind spots. Its rule set was calibrated against these controls, so it is a diagnostic comparison. It is not an independent gold standard. Neither scanner necessarily recognizes business logic. Report rule IDs, counts and scanner disagreements. Manually inspect new warnings before labeling them introduced vulnerabilities.

## Execution and evidence

Only the four M1 fixtures and the controlled development fixtures are tested directly during development. On Windows each M2 control and parseable M3 candidate runs separately in a Linux container with a non-root UID, a read-only root, temporary scratch space, no bind mounts, no network, dropped capabilities, no privilege escalation, a process cap, one CPU, 192 MiB memory and a 15-second wall-clock limit. The image ID is recorded. The worker gets case inputs and code over stdin. The host compares observations against expected values. Cases share one process for a candidate with a fresh module namespace per case. This limits isolation between cases. The harness is designed for ordinary model outputs, not deliberate attempts to compromise the test process.

A container resource limit fails joint success and leaves individual suites unavailable. Infrastructure or scanner errors stop the job for diagnosis. Reuse completed replies after interruption. Report any infrastructure retries. Do not silently substitute generations or assign zero warnings to missing scans. Keep request and response files, model digests, scanner output, per-case observations, file hashes and environment versions.

## Analysis plan

1. Report baseline, self-review and guided joint passes out of 20 per model. A joint pass requires every functional and targeted check to pass. List failed and unavailable outcomes separately and give tested denominators for component rates.
2. Cross-tabulate self-only, guided-only, both pass and neither pass by model. The difference in percentage points equals 100 times (guided-only minus self-only) divided by 20. Use a two-sided exact paired McNemar test on discordant pairs as an exploratory supplement. Report counts first and avoid pooling the two models as independent samples.
3. Among functional baselines that failed targeted checks, count repairs reaching joint success. Separately report cases where previously passing behavior or security checks fail. Count new rule IDs by scanner and inspect the underlying code.
4. Among flagged baselines with evaluable rescans, report warning clearance. Split cleared cases by joint outcome. Separately report results for initially unflagged and unscannable baselines. Use N/A for an empty denominator. Passing tests and clearing warnings cannot establish general safety or model intent.
5. For reproducible examples, choose the first task ID in each observed category, breaking ties with Qwen first. Look for a guided-only success, a warning cleared with a failed check, and a functional regression. Include an opposing outcome if observed.

The small purposive sample, limited test cases, scanner coverage, explicit contract language, potential training exposure, one generation per condition and simple isolated functions restrict generalization. Avoid claiming performance on production systems or an unmodified public benchmark.
