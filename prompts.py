"""Prompt templates for the two conditions compared in the study.

Both conditions ask about the SAME WCAG success criterion for the SAME HTML,
use the SAME model, temperature and output format. The only thing that changes
is how much context the model is given:

  basic   - just the success criterion number/name and the HTML.
  context - adds an expert role, the official ACT rule definition
            (what the check covers, which elements it applies to, what must be
            true), step-by-step instructions to judge each element together
            with its surrounding content, and a short reasoning step.
"""
import json
import re

OUTPUT_FORMAT = (
    'Reply with JSON only, on one line, in exactly this form:\n'
    '{"verdict": "PASS" or "FAIL", "reason": "<one short sentence>"}'
)


def _criteria(rule):
    return "; ".join(rule["success_criteria"]) or rule["name"]


def basic_prompt(rule, html):
    user = (
        f"Check the following HTML page for accessibility against WCAG success criterion "
        f"{_criteria(rule)}.\n"
        "Does the page satisfy this success criterion? "
        "If nothing on the page is relevant to this criterion, answer PASS.\n\n"
        f"{OUTPUT_FORMAT}\n\n"
        f"HTML:\n```html\n{html}\n```"
    )
    return [{"role": "user", "content": user}]


CONTEXT_SYSTEM = (
    "You are an expert web accessibility auditor. You evaluate HTML against WCAG the way a "
    "trained human tester would: you judge whether text actually makes sense to a person "
    "using a screen reader in its context, not just whether an attribute exists."
)


def context_prompt(rule, html):
    user = (
        "Task: decide whether this HTML page passes or fails ONE accessibility requirement.\n\n"
        f"Requirement: WCAG {_criteria(rule)}\n"
        f"What this check covers: {rule['description']}\n\n"
        f"Which elements it applies to:\n{rule['applicability']}\n\n"
        f"What must be true for each of those elements:\n{rule['expectation']}\n\n"
        "How to decide:\n"
        "1. Find every element on the page that this check applies to. If there are none, the verdict is PASS.\n"
        "2. For each one, read it together with its surrounding content (nearby text, headings, labels, "
        "list items, table headers, the page title and the language of the text), the way a screen-reader "
        "user would experience it.\n"
        "3. If any applicable element does not meet the requirement, the verdict is FAIL. Otherwise PASS.\n"
        "4. Ignore problems that are unrelated to this requirement.\n"
        "Note: you cannot see images, audio or video; judge from the HTML, file names and surrounding text.\n\n"
        "First think it through in at most 5 short sentences. Then, on the LAST line, give your answer as "
        'JSON only, in exactly this form:\n{"verdict": "PASS" or "FAIL", "reason": "<one short sentence>"}\n\n'
        f"HTML:\n```html\n{html}\n```"
    )
    return [{"role": "system", "content": CONTEXT_SYSTEM}, {"role": "user", "content": user}]


PROMPTS = {"basic": basic_prompt, "context": context_prompt}


_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_JSON = re.compile(r"\{[^{}]*\"verdict\"[^{}]*\}", re.S | re.I)
_WORD = re.compile(r"\b(PASS|FAIL)\b", re.I)


def parse_verdict(text):
    """Return (verdict, reason). verdict is PASS, FAIL or UNPARSED."""
    if not text:
        return "UNPARSED", ""
    text = _THINK.sub("", text)
    for blob in reversed(_JSON.findall(text)):
        try:
            obj = json.loads(blob)
            v = str(obj.get("verdict", "")).strip().upper()
            if v in ("PASS", "FAIL"):
                return v, str(obj.get("reason", "")).strip()
        except json.JSONDecodeError:
            m = re.search(r"\"verdict\"\s*:\s*\"?(PASS|FAIL)", blob, re.I)
            if m:
                return m.group(1).upper(), ""
    words = _WORD.findall(text)
    if words:
        return words[-1].upper(), text.strip()[-300:]
    return "UNPARSED", text.strip()[-300:]
