# Context-dependent accessibility test cases (from W3C ACT Rules)

Subset of the official W3C ACT Rules test cases, limited to the 13 rules that require human
judgement (is this link text, heading, label, page title or alt text meaningful in context?).

Source: W3C ACT Rules test cases file
https://www.w3.org/WAI/content-assets/wcag-act-rules/testcases.json
(downloaded 14 Dec 2026; the full file has 1,211 test cases across 87 rules).
Tool data: W3C ACT implementation reports (w3c/wcag-act-rules repo, updated 7 Dec 2026).
License: W3C / ACT Rules Community Group test cases, see https://act-rules.github.io/pages/license/

## What is inside

| File / folder | What it is |
|---|---|
| `index.csv` | One row per test case: rule, WCAG success criterion, expected result, file to use |
| `html_for_llm/` | The HTML to give the LLM (answer-leaking titles removed, image links made absolute) |
| `html_original/` | The untouched HTML exactly as W3C publishes it |
| `tool_support_by_rule.csv` | For each of the 13 rules, how each registered tool implements it (complete / partial / not implemented) |
| `tool_support_summary.csv` | Per tool: how many of these 13 judgement rules it fully supports vs. the other 74 ACT rules |
| `tool_case_outcomes.csv` | Each tool's published outcome on each test case (from the W3C implementation reports); used as the baseline. A tool with no result, or only "cantTell" (needs manual review), counts as not detecting the problem |
| `rules_context.json` | The official definition of each rule (description, applicability, expectation), used by the context-aware prompt |

## Counts (205 test cases, 13 rules)

| Rule ID | Rule | WCAG SC | Passed | Failed | Inapplicable | Needs image/media |
|---|---|---|---|---|---|---|
| c4a8a4 | HTML page title is descriptive | 2.4.2 | 3 | 3 | 1 | 0 |
| qt1vmo | Image accessible name is descriptive | 1.1.1 | 3 | 3 | 10 | 8 |
| e88epe | Image not in the accessibility tree is decorative | 1.1.1 | 5 | 5 | 10 | 12 |
| off6ek | HTML element language subtag matches language | 3.1.2 | 5 | 4 | 5 | 3 |
| ucwvc8 | HTML page language subtag matches default language | 3.1.1 | 4 | 5 | 6 | 3 |
| cc0f0a | Form field label is descriptive | 2.4.6 | 7 | 6 | 3 | 0 |
| b49b2e | Heading is descriptive | 2.4.6 | 6 | 4 | 2 | 1 |
| 36b590 | Error message describes invalid form field value | 3.3.1 | 3 | 5 | 1 | 0 |
| aizyf1 | Link is descriptive | 2.4.9 | 4 | 5 | 3 | 2 |
| 5effbb | Link in context is descriptive | 2.4.4, 2.4.9 | 9 | 6 | 3 | 2 |
| b20e66 | Links with identical accessible names have equivalent purpose | 2.4.9 | 12 | 6 | 3 | 1 |
| fd3a94 | Links with identical names and same context serve equivalent purpose | 2.4.4, 2.4.9 | 9 | 8 | 7 | 5 |
| 9bd38c | Content has alternative for visual reference | 1.3.3 | 15 | 4 | 2 | 3 |
| **Total** | | | **85** | **64** | **56** | **40** |

165 of the 205 cases are text-only HTML.
The 40 marked "needs image/media" reference an image or other file that a text-only model cannot
see; they are excluded from the experiments.

## index.csv columns

- `case_id` – rule ID + short test case hash (also the file name)
- `expected` – official answer: passed / failed / inapplicable
- `binary_label` – FAIL if expected = failed, otherwise PASS (inapplicable counts as PASS,
  because inapplicable content does not violate the requirement). Use this for accuracy,
  precision, recall, F1 and false-positive rate.
- `testcase_title` – e.g. "Failed Example 3" (not shown to the model)
- `needs_image_or_media` – yes/no
- `title_was_neutralised` – yes if the original page `<title>` gave the answer away
- `llm_input_file` – HTML file inserted into the prompt
- `original_url` – the official W3C page for that test case

## Answer leakage

In 74 of the original pages the `<title>` element states the expected outcome ("Passed Example 4",
"Failed Example 2", ...), which a model could read. The files in `html_for_llm/` replace those titles
with "Test page". The title-descriptiveness rule (c4a8a4) uses real titles, which were kept.

## Labels

Positive class = FAIL (a violation is present). A false positive is a FAIL verdict on a case whose
official outcome is passed or inapplicable.
