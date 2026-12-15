# Results summary

Answers analysed: 204 (0 failed requests excluded). Positive class = FAIL (accessibility problem present). Values are mean ± SD over repeated runs.

## Table 0. Existing automated tools on the same cases

From the W3C ACT implementation reports (each tool's published results on these exact test cases). 'Flagged for manual review' = the tool could not decide (cantTell), counted as not detected.

| tool | version | cases | problems_detected | accuracy | precision | recall | f1 | false-positive rate | flagged_for_manual_review | problems_among_flagged | recall_if_flags_reviewed |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Axe-core | 4.14.1 | 52 | 0 of 26 | 0.500 | – | 0.000 | – | 0.000 | 2 | 2 | 0.077 |
| Alfa (fully automated) | 0.118.0 | 52 | 0 of 26 | 0.500 | – | 0.000 | – | 0.000 | 13 | 9 | 0.346 |
| QualWeb | 3.0.0 | 52 | 0 of 26 | 0.500 | – | 0.000 | – | 0.000 | 7 | 6 | 0.231 |
| Equal Access Accessibility Checker | 3.1.42-rc.0 | 52 | 0 of 26 | 0.500 | – | 0.000 | – | 0.000 | 0 | 0 | 0.000 |

What the tools did with the cases that contain a real violation:

| tool | no check for this rule | deferred to manual review | passed / not applicable | reported a violation |
|---|---|---|---|---|
| Axe-core | 24 | 2 | 0 | 0 |
| Alfa (fully automated) | 16 | 9 | 1 | 0 |
| QualWeb | 20 | 6 | 0 | 0 |
| Equal Access Accessibility Checker | 26 | 0 | 0 | 0 |

Fully automated tools do not implement these context-dependent rules by design; they report nothing or defer the item to manual review. Their 0% recall is therefore a coverage gap (the gap this study addresses), not a measured error rate. Their accuracy of about 0.70 only reflects that 70% of the cases pass.

## Table 0b. Human review workload (assumes a person reviews every flagged item correctly)

Fair comparison: an automated tool plus a person who checks everything the tool flags, versus an LLM plus a person who checks everything the LLM flags. Checking all cases by hand finds 100% but means reviewing every case.

| approach | items_to_check | problems_found | recall |
|---|---|---|---|
| Axe-core + person reviews what it flags | 2.00 | 2 of 26 | 0.08 |
| Alfa (fully automated) + person reviews what it flags | 13.00 | 9 of 26 | 0.35 |
| QualWeb + person reviews what it flags | 7.00 | 6 of 26 | 0.23 |
| Equal Access Accessibility Checker + person reviews what it flags | 0.00 | 0 of 26 | 0.00 |
| openai/gpt-oss-20b (Basic) + person reviews what it flags | 14.50 | 9 of 26 | 0.35 |
| openai/gpt-oss-20b (Context-aware) + person reviews what it flags | 25.50 | 20 of 26 | 0.79 |

## Table 1. Detection performance

| model | prompt | cases | runs | accuracy | precision | recall | f1 | false-positive rate | TP | FP | TN | FN | unparsed_% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openai/gpt-oss-20b | Basic | 52 | 2 | 0.559 ± 0.002 | 0.627 ± 0.055 | 0.346 ± 0.054 | 0.443 ± 0.031 | 0.218 ± 0.073 | 18 | 11 | 39 | 34 | 0.0 |
| openai/gpt-oss-20b | Context-aware | 52 | 2 | 0.794 ± 0.008 | 0.804 ± 0.005 | 0.788 ± 0.027 | 0.796 ± 0.017 | 0.200 ± 0.011 | 41 | 10 | 40 | 11 | 0.0 |

## Table 2. Reliability across repeated runs

| model | prompt | cases_all_runs_agree_% | fleiss_kappa | majority_vote_accuracy | majority_vote_fpr |
|---|---|---|---|---|---|
| openai/gpt-oss-20b | Basic | 92.000 | 0.802 | 0.562 | 0.208 |
| openai/gpt-oss-20b | Context-aware | 84.000 | 0.680 | 0.841 | 0.174 |

Fleiss' kappa: below 0.20 slight, 0.21–0.40 fair, 0.41–0.60 moderate, 0.61–0.80 substantial, above 0.80 almost perfect agreement.

## Table 3. Basic vs context-aware (exact McNemar test, majority vote per case)

| model | cases | basic_right_context_wrong | context_right_basic_wrong | p_value | significant_at_0.05 |
|---|---|---|---|---|---|
| openai/gpt-oss-20b | 52 | 6 | 16 | 0.0525 | no |

## Table 4. Accuracy per rule

| rule_id | rule_name | wcag_sc | openai/gpt-oss-20b (Basic) | openai/gpt-oss-20b (Context-aware) |
|---|---|---|---|---|
| 36b590 | Error message describes invalid form field value | 3.3.1 | 1.000 | 0.875 |
| 5effbb | Link in context is descriptive | 2.4.4;2.4.9 | 0.750 | 0.750 |
| 9bd38c | Content has alternative for visual reference | 1.3.3 | 0.500 | 0.750 |
| aizyf1 | Link is descriptive | 2.4.9 | 0.750 | 0.875 |
| b20e66 | Links with identical accessible names have equivalent purpose | 2.4.9 | 0.625 | 1.000 |
| b49b2e | Heading is descriptive | 2.4.6 | 0.625 | 0.875 |
| c4a8a4 | HTML page title is descriptive | 2.4.2 | 0.375 | 1.000 |
| cc0f0a | Form field label is descriptive | 2.4.6 | 0.250 | 0.875 |
| e88epe | Image not in the accessibility tree is decorative | 1.1.1 | 0.750 | 0.625 |
| fd3a94 | Links with identical accessible names and same context serve equivalent purpose | 2.4.4;2.4.9 | 0.625 | 1.000 |
| off6ek | HTML element language subtag matches language | 3.1.2 | 0.500 | 0.500 |
| qt1vmo | Image accessible name is descriptive | 1.1.1 | 0.250 | 0.500 |
| ucwvc8 | HTML page language subtag matches default language | 3.1.1 | 0.167 | 0.667 |

Figures: figures/overall_metrics.png, figures/per_rule_accuracy.png, figures/tools_vs_llms.png
