# Context-Aware Prompting of LLMs for Web Accessibility Testing

Automated accessibility checkers such as axe-core handle machine-checkable rules well (missing alt
attribute, missing form label), but they cannot judge issues that depend on meaning and context:
whether link text describes its destination, whether a heading describes its section, whether alt text
describes the image. These checks are left to manual review.

This project evaluates whether existing large language models can perform these context-dependent
checks, and whether **context-aware prompting** improves accuracy, reliability and false-positive rate
compared with **basic prompting**. No model is trained or fine-tuned; models are evaluated as-is
against manually verified test cases.

## Key results

Main experiment: 165 W3C ACT test cases (49 with a violation, 116 without), 3 open-weight models,
basic vs context-aware prompt. Positive class = violation present.

| Approach | Recall | False-positive rate | Accuracy | F1 | Basic vs context-aware (McNemar) |
|---|---|---|---|---|---|
| 4 automated tools (axe-core, Alfa, QualWeb, IBM Equal Access) | 0.00 | 0.00–0.02 | 0.69–0.70 | – | – |
| gpt-oss-120b, basic | 0.53 | 0.34 | 0.62 | 0.45 | |
| gpt-oss-120b, context-aware | **0.82** | **0.27** | **0.76** | **0.67** | p = 0.003 |
| gpt-oss-20b, basic | 0.43 | 0.24 | 0.66 | 0.43 | |
| gpt-oss-20b, context-aware | **0.78** | 0.33 | **0.70** | **0.61** | p = 0.43 (n.s.) |
| qwen3.8-27b, basic | 0.55 | 0.34 | 0.62 | 0.47 | |
| qwen3.8-27b, context-aware | **0.80** | **0.24** | **0.77** | **0.67** | p = 0.001 |

- **Coverage gap:** none of the four automated tools reported any of the 49 context-dependent
  violations. They either have no check for these rules or defer the item to manual review
  (see `results/summary.md`, Table 0).
- **Context helps every model:** recall rose from 0.43–0.55 to 0.78–0.82 and F1 from about 0.45 to
  about 0.65. The improvement is statistically significant for the two larger models.
- **Model size matters:** for the small 20B model, context also raised the false-positive rate
  (0.24 → 0.33), so its overall improvement is not significant.
- **Reliability (gpt-oss-20b, 52 balanced cases, 2 runs):** basic answers were more stable across runs
  (92% of cases identical, Fleiss' κ = 0.80) than context-aware answers (84%, κ = 0.68), but context-aware
  answers were far more accurate (0.79 vs 0.56 per run; 0.84 vs 0.56 by majority vote). Context trades
  some run-to-run stability for much higher accuracy.
- **Practical role, triage:** a reviewer who checks the items flagged by a context-aware model
  (67–76 of 165) finds 78–82% of the violations; reviewing everything the tools flag finds at most 35%.

![Existing tools vs LLMs](results/figures/tools_vs_llms.png)

![Basic vs context-aware prompting](results/figures/overall_metrics.png)

## Research questions

| RQ | Question |
|---|---|
| RQ1 | Can LLMs detect context-dependent accessibility violations that automated tools miss? |
| RQ2 | Does context-aware prompting improve accuracy, precision, recall and F1 over basic prompting? |
| RQ3 | Does context-aware prompting reduce false positives? |
| RQ4 | How consistent are the models' answers across repeated runs? |
| RQ5 | Does the effect hold across model sizes and model families? |

## Method

**Dataset.** W3C ACT Rules test cases for the 13 rules that require human judgement
(WCAG 2.x success criteria 1.1.1, 1.3.3, 2.4.2, 2.4.4, 2.4.6, 2.4.9, 3.1.1, 3.1.2, 3.3.1).
Each test case is a small HTML page with an official expected outcome (passed / failed / inapplicable);
inapplicable is treated as no violation. Cases that require seeing an image, audio or video were
excluded, leaving 165 cases. In 74 test pages the `<title>` element states the expected outcome
(e.g. "Failed Example 3"); these titles were replaced with a neutral title before prompting to prevent
answer leakage. Details: [`ACT_context_dataset/README.md`](ACT_context_dataset/README.md).

**Conditions.** Both prompts ask about the same WCAG success criterion for the same HTML, with the same
model, temperature (0.7) and output format (`{"verdict": "PASS" | "FAIL", "reason": ...}`). Only the
amount of context differs:

- *Basic:* the success criterion and the HTML.
- *Context-aware:* adds an expert-auditor role, the ACT rule definition (scope, applicability,
  expectation), instructions to judge each applicable element together with its surrounding content,
  and a short reasoning step.

Full prompts for one example case: [`prompt_examples.md`](prompt_examples.md).

**Models** (open-weight, served through the Groq API, evaluated on 14 December 2026):

| Model | Developer | Role in the design |
|---|---|---|
| `openai/gpt-oss-20b` | OpenAI | small model |
| `openai/gpt-oss-120b` | OpenAI | large model, same family |
| `qwen/qwen3.8-27b` | Alibaba | different model family |

Reasoning effort was set to `low` for gpt-oss and thinking was disabled for Qwen (recorded per answer).

**Experiments.**

| Experiment | Design | Answers |
|---|---|---|
| A: accuracy | 3 models × 2 prompts × 165 cases × 1 run | 990 |
| B: reliability | gpt-oss-20b × 2 prompts × 52 cases (4 per rule, balanced: 26 with a violation, 26 without) × 2 runs; run 1 reused from Experiment A | 204 |
| Tool baseline | axe-core 4.14.1, Alfa 0.118.0, QualWeb 3.0.0, IBM Equal Access 3.1.42-rc.0 on the same cases, from the published W3C ACT implementation reports | – |

**Metrics.** Accuracy, precision, recall, F1 and false-positive rate (positive class = violation).
Basic and context-aware prompting are compared per model with an exact McNemar test paired by case.
Reliability is measured as the share of cases on which both runs agree and as Fleiss' kappa. A third run
was planned but not completed: the provider's free tier limits this model to 100 requests per day, so
Experiment B uses two runs (50 of the 52 cases have both runs).

## Repository structure

```
├── ACT_context_dataset/        test cases, labels, rule definitions, tool outcomes
│   ├── index.csv               one row per test case with the expected outcome
│   ├── html_for_llm/           HTML sent to the models (answer-revealing titles removed)
│   ├── html_original/          HTML as published by W3C
│   ├── rules_context.json      ACT rule definitions used by the context-aware prompt
│   └── tool_case_outcomes.csv  published tool outcome per test case
├── prompts.py                  prompt templates and answer parser
├── run_experiment.py           sends test cases to the models and logs every answer
├── analyze_results.py          metrics, statistical tests, tables and figures
├── prompt_examples.md          both prompts written out for one test case
├── results/                    Experiment A: raw answers, tables, figures, summary.md
└── results_reliability/        Experiment B
```

## Reproducing the results

Requires Python 3.9+ and an API key for any OpenAI-compatible endpoint (the study used Groq).

```bash
pip install -r requirements.txt
export GROQ_API_KEY=...            # Windows PowerShell: $env:GROQ_API_KEY="..."

# Experiment A
python run_experiment.py --base-url https://api.groq.com/openai/v1 --api-key-env GROQ_API_KEY \
  --model openai/gpt-oss-20b,openai/gpt-oss-120b,qwen/qwen3.8-27b \
  --runs 1 --workers 3 --sleep 5 --out results/raw_results.csv

# Experiment B (reuses run 1 from Experiment A; --runs 3 adds a third run where quota allows)
python run_experiment.py --base-url https://api.groq.com/openai/v1 --api-key-env GROQ_API_KEY \
  --model openai/gpt-oss-20b --pilot 4 --runs 2 --workers 1 --sleep 5 \
  --reuse-from results/raw_results.csv --out results_reliability/raw_results.csv

# Tables and figures
python analyze_results.py --all
```

`run_experiment.py` resumes where it stopped, waits when the provider reports a per-minute limit, and
stops sending to a model that reaches its daily limit; run the same command again later to complete it.
`--mock` runs the pipeline with simulated answers for testing; simulated output is labelled as such.

## Limitations

- Few test cases per rule (7–20), and the test cases are short synthetic pages rather than real websites.
- The ACT test cases are public, so the models may have seen them during training.
- Experiment A uses a single run per condition at temperature 0.7; Experiment B measures run-to-run
  variation with two runs on one model only.
- Cases that require viewing images or media were excluded.
- Tool results come from the tools' published W3C implementation reports; "cannot tell" (deferred to
  manual review) is counted as not detected.

## Data sources

- Test cases and rule definitions: W3C ACT Rules Community Group,
  <https://www.w3.org/WAI/standards-guidelines/act/rules/> (license: <https://act-rules.github.io/pages/license/>).
- Tool outcomes: W3C ACT implementation reports, <https://github.com/w3c/wcag-act-rules>.
