# Does Bandit feedback improve secure code repair without breaking functionality?

**IS-864 · AI in Information Security · Syed Fakhr Ali · 453608**  
Working protocol v0.1 · 25 December 2026 · Solo project

## Question and contribution

For the same Python task, model and initial program, does a single repair with Bandit findings pass both functional and targeted security tests more often than an unaided review? A second question concerns misleading improvements. How often does a flagged program lose its Bandit warnings yet fail a targeted test or lose functionality?

Previous work motivates both parts. [Feedback-Driven Security Patching](https://www.mdpi.com/2624-800X/5/4/110) reports different improvements depending on the evaluating scanner. [Peng et al., CWEval](https://arxiv.org/abs/2501.08200) show why a useful implementation may still fail a security requirement. This study combines a controlled comparison on two local models with a separate examination of disagreements among scanners and behavioral tests. Its contribution is a small, reproducible comparison under specified conditions. It cannot establish general model rankings.

## Two-day work plan

| When, Pakistan time | Milestone | Completion evidence |
|---|---|---|
| 25 Dec evening | 1. Feasibility | Four known controls, both local models, six pilot replies, two verified pairs and a status file. |
| 25 Dec night to 26 Dec morning | 2. Tasks and tests | Task register with source IDs and licenses, separate test suites, isolation checks, frozen prompts and scanner rules. |
| 26 Dec | 3. Experiment | A small end-to-end dry run followed by the formal run. Verify all task/model pairs and preserve raw records. |
| 26 Dec evening to 27 Dec morning | 4. Analysis | Reconciled tables, paired chart, scanner disagreements, regressions and traceable examples. |
| 27 Dec before the two-day window closes | 5. Submission | Brief review and report, slides, code, dataset, outputs, reproduction notes and a timed defense rehearsal. |

These are working targets. No exact institutional deadline or grading rubric was provided.

## Experimental design

1. Start with CWEval Python tasks. Review SecurityEval and LLMSecEval for suitable additions when needed. Keep approximately 20 distinct, self-contained tasks with clear input/output contracts and meaningful local checks. Record original IDs, source revision, licenses, adaptations, intended weakness, and reasons for exclusions. Keep original tasks distinct from adaptations. Freeze the sample before examining formal results. Do not select tasks based on which model fails.
2. Require at least one effective functional and one effective targeted security test per task. Run known-good, known-weak and broken controls first. Reject tests that pass on empty execution or mistake a refusal to perform the task for a complete repair. Keep tests out of the prompts. The pilot verification-code task remains outside the study.
3. Use Qwen2.5-Coder 7B Instruct and DeepSeek-Coder 6.7B Instruct sequentially in Ollama. Both use Q4_K_M. Record the model digests, version, parameters and elapsed time. Pilot settings are temperature 0, seed 453608, context 4096, response limit 512 tokens. Reassess truncation before freezing the formal protocol. A fixed seed does not guarantee identical outputs on every device.
4. For each task and model, generate one baseline. Give both repairs exactly that source and task in separate, fresh conversations. Use the same instruction, model, settings and output budget. Append only the baseline Bandit findings in the guided branch. Retain empty findings as an explicit empty list. Never feed back Semgrep, the other repair or test outcomes. Save and recheck original source hashes and request bodies.
5. Scan all three versions. Record Bandit and Semgrep versions and frozen rules, rule IDs, locations, severity, and scan errors. Count a skipped or failed scan as missing. Check rule coverage per task. Exclude suppression directives from consideration by disabling their effect. Run model code only inside a disposable isolated environment without secrets, external networking or writable host folders and with resource limits. Never run it directly on the laptop.
6. With 20 tasks, there are 40 model/task pairs, 40 baselines and 80 repairs. The pilot's six outputs are excluded. Keep malformed, truncated and failed attempts. Reattempt only documented infrastructure failures using identical inputs. Retain all records and report missing cases and reasons. Never choose the best of multiple replies.

## Scoring to freeze before the formal run

| Measure | Rule |
|---|---|
| Primary outcome | A program passes every effective functional and security test. Both suites must execute and contain tests. Report numerator and denominator per model and condition. |
| Paired gain | For each model, count guided-only wins, self-only wins, both pass and neither passes. The difference in percentage points is 100 × (guided-only wins − self-only wins) / paired tasks. |
| Genuine repair | Among baselines that passed functionality and failed a security test, count repairs passing both suites. Keep initially passing cases separate. |
| Warning clearance | Among baselines with Bandit flags, count successful rescans with zero Bandit flags. Split those cases by joint outcome and show both failure types. Avoid inferring intent from a cleared warning. |
| Regression | Among initially passing cases, count pass-to-fail transitions separately for functionality and targeted security. Track newly appearing scanner rule IDs separately and manually review location changes. A new alert alone does not prove a new flaw. |
| Scanner agreement | Compare each scanner with targeted outcomes. Show the zero-Bandit baseline stratum separately. Semgrep is a second perspective with overlapping coverage. |
| Failures and missingness | Invalid model output or candidate timeout fails joint success. Keep unevaluated component tests marked unavailable. Infrastructure errors require recovery or explicit missingness and paired denominators. Label zero denominators N/A. |

Report model-level raw counts first. With 20 tasks, one changed outcome shifts a model's rate by five percentage points. The two models share tasks, so avoid treating all 120 outputs as independent observations. Show paired discordances and use an exact two-sided McNemar test per model only as exploratory support if appropriate. Discuss small sample size, one generation per condition, possible benchmark exposure, limited scanner coverage and incomplete tests.

Select examples by a reproducible rule. Use the first task ID with a guided-only success, the first with a cleared warning but failed test, and the first functional regression, if present. Include contrary results. If an example class never occurs, report that absence.

## Implementation references

- [Ollama for Windows](https://docs.ollama.com/windows) and [chat API](https://docs.ollama.com/api/chat)
- [Qwen model tag](https://ollama.com/library/qwen2.5-coder:7b-instruct-q4_K_M) and [DeepSeek model tag](https://ollama.com/library/deepseek-coder:6.7b-instruct-q4_K_M)
- [Bandit B311 documentation](https://bandit.readthedocs.io/en/latest/blacklists/blacklist_calls.html#b311-random) and [Semgrep CLI reference](https://docs.semgrep.dev/cli-reference)
- [CWEval artifact](https://github.com/Co1lin/CWEval)
