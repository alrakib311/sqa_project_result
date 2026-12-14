# Results summary

Answers analysed: 990 (0 failed requests excluded). Positive class = FAIL (accessibility problem present). Values are mean ± SD over repeated runs.

## Table 0. Existing automated tools on the same cases

From the W3C ACT implementation reports (each tool's published results on these exact test cases). 'Flagged for manual review' = the tool could not decide (cantTell), counted as not detected.

| tool | version | cases | problems_detected | accuracy | precision | recall | f1 | false-positive rate | flagged_for_manual_review | problems_among_flagged | recall_if_flags_reviewed |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Axe-core | 4.14.1 | 165 | 0 of 49 | 0.691 | 0.000 | 0.000 | – | 0.017 | 10 | 5 | 0.102 |
| Alfa (fully automated) | 0.118.0 | 165 | 0 of 49 | 0.703 | – | 0.000 | – | 0.000 | 44 | 17 | 0.347 |
| QualWeb | 3.0.0 | 165 | 0 of 49 | 0.691 | 0.000 | 0.000 | – | 0.017 | 31 | 13 | 0.265 |
| Equal Access Accessibility Checker | 3.1.42-rc.0 | 165 | 0 of 49 | 0.691 | 0.000 | 0.000 | – | 0.017 | 0 | 0 | 0.000 |

What the tools did with the cases that contain a real violation:

| tool | no check for this rule | deferred to manual review | passed / not applicable | reported a violation |
|---|---|---|---|---|
| Axe-core | 44 | 5 | 0 | 0 |
| Alfa (fully automated) | 31 | 17 | 1 | 0 |
| QualWeb | 36 | 13 | 0 | 0 |
| Equal Access Accessibility Checker | 49 | 0 | 0 | 0 |

Fully automated tools do not implement these context-dependent rules by design; they report nothing or defer the item to manual review. Their 0% recall is therefore a coverage gap (the gap this study addresses), not a measured error rate. Their accuracy of about 0.70 only reflects that 70% of the cases pass.

## Table 0b. Human review workload (assumes a person reviews every flagged item correctly)

Fair comparison: an automated tool plus a person who checks everything the tool flags, versus an LLM plus a person who checks everything the LLM flags. Checking all cases by hand finds 100% but means reviewing every case.

| approach | items_to_check | problems_found | recall |
|---|---|---|---|
| Axe-core + person reviews what it flags | 10.00 | 5 of 49 | 0.10 |
| Alfa (fully automated) + person reviews what it flags | 44.00 | 17 of 49 | 0.35 |
| QualWeb + person reviews what it flags | 31.00 | 13 of 49 | 0.27 |
| Equal Access Accessibility Checker + person reviews what it flags | 0.00 | 0 of 49 | 0.00 |
| openai/gpt-oss-120b (Basic) + person reviews what it flags | 66.00 | 26 of 49 | 0.53 |
| openai/gpt-oss-120b (Context-aware) + person reviews what it flags | 71.00 | 40 of 49 | 0.82 |
| openai/gpt-oss-20b (Basic) + person reviews what it flags | 49.00 | 21 of 49 | 0.43 |
| openai/gpt-oss-20b (Context-aware) + person reviews what it flags | 76.00 | 38 of 49 | 0.78 |
| qwen/qwen3.8-27b (Basic) + person reviews what it flags | 67.00 | 27 of 49 | 0.55 |
| qwen/qwen3.8-27b (Context-aware) + person reviews what it flags | 67.00 | 39 of 49 | 0.80 |

## Table 1. Detection performance

| model | prompt | cases | runs | accuracy | precision | recall | f1 | false-positive rate | TP | FP | TN | FN | unparsed_% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | Basic | 165 | 1 | 0.618 | 0.394 | 0.531 | 0.452 | 0.345 | 26 | 40 | 76 | 23 | 0.0 |
| openai/gpt-oss-120b | Context-aware | 165 | 1 | 0.758 | 0.563 | 0.816 | 0.667 | 0.267 | 40 | 31 | 85 | 9 | 0.0 |
| openai/gpt-oss-20b | Basic | 165 | 1 | 0.661 | 0.429 | 0.429 | 0.429 | 0.241 | 21 | 28 | 88 | 28 | 0.0 |
| openai/gpt-oss-20b | Context-aware | 165 | 1 | 0.703 | 0.500 | 0.776 | 0.608 | 0.328 | 38 | 38 | 78 | 11 | 0.0 |
| qwen/qwen3.8-27b | Basic | 165 | 1 | 0.624 | 0.403 | 0.551 | 0.466 | 0.345 | 27 | 40 | 76 | 22 | 0.0 |
| qwen/qwen3.8-27b | Context-aware | 165 | 1 | 0.770 | 0.582 | 0.796 | 0.672 | 0.241 | 39 | 28 | 88 | 10 | 0.0 |

(Reliability needs repeated runs: see results_reliability/summary.md.)

## Table 3. Basic vs context-aware (exact McNemar test, majority vote per case)

| model | cases | basic_right_context_wrong | context_right_basic_wrong | p_value | significant_at_0.05 |
|---|---|---|---|---|---|
| openai/gpt-oss-120b | 165 | 16 | 39 | 0.0027 | yes |
| openai/gpt-oss-20b | 165 | 25 | 32 | 0.4270 | no |
| qwen/qwen3.8-27b | 165 | 14 | 38 | 0.0012 | yes |

## Table 4. Accuracy per rule

| rule_id | rule_name | wcag_sc | openai/gpt-oss-120b (Basic) | openai/gpt-oss-120b (Context-aware) | openai/gpt-oss-20b (Basic) | openai/gpt-oss-20b (Context-aware) | qwen/qwen3.8-27b (Basic) | qwen/qwen3.8-27b (Context-aware) |
|---|---|---|---|---|---|---|---|---|
| 36b590 | Error message describes invalid form field value | 3.3.1 | 0.889 | 0.889 | 0.889 | 1.000 | 0.889 | 0.889 |
| 5effbb | Link in context is descriptive | 2.4.4;2.4.9 | 0.750 | 0.750 | 0.812 | 0.625 | 0.875 | 0.625 |
| 9bd38c | Content has alternative for visual reference | 1.3.3 | 0.667 | 0.556 | 0.833 | 0.389 | 0.444 | 0.556 |
| aizyf1 | Link is descriptive | 2.4.9 | 1.000 | 0.900 | 0.800 | 0.900 | 0.900 | 0.900 |
| b20e66 | Links with identical accessible names have equivalent purpose | 2.4.9 | 0.550 | 0.700 | 0.600 | 0.700 | 0.600 | 0.850 |
| b49b2e | Heading is descriptive | 2.4.6 | 0.545 | 0.909 | 0.545 | 0.818 | 0.545 | 0.909 |
| c4a8a4 | HTML page title is descriptive | 2.4.2 | 0.429 | 1.000 | 0.571 | 1.000 | 0.286 | 0.714 |
| cc0f0a | Form field label is descriptive | 2.4.6 | 0.562 | 0.812 | 0.500 | 0.750 | 0.562 | 0.938 |
| e88epe | Image not in the accessibility tree is decorative | 1.1.1 | 0.750 | 0.875 | 0.750 | 0.750 | 0.750 | 0.625 |
| fd3a94 | Links with identical accessible names and same context serve equivalent purpose | 2.4.4;2.4.9 | 0.474 | 0.684 | 0.684 | 0.579 | 0.526 | 0.632 |
| off6ek | HTML element language subtag matches language | 3.1.2 | 0.818 | 0.909 | 0.727 | 0.727 | 0.909 | 0.909 |
| qt1vmo | Image accessible name is descriptive | 1.1.1 | 0.375 | 0.625 | 0.375 | 0.750 | 0.375 | 0.625 |
| ucwvc8 | HTML page language subtag matches default language | 3.1.1 | 0.333 | 0.583 | 0.417 | 0.667 | 0.500 | 0.917 |

Figures: figures/overall_metrics.png, figures/per_rule_accuracy.png, figures/tools_vs_llms.png
