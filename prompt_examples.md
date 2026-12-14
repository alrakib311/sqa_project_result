# Prompt examples

Test case `5effbb_b2a671d96a` (rule 5effbb, Link in context is descriptive). Official answer: FAIL.

```text

============================== BASIC PROMPT ==============================
[user]
Check the following HTML page for accessibility against WCAG success criterion 2.4.4 Link Purpose (In Context) (Level A).
Does the page satisfy this success criterion? If nothing on the page is relevant to this criterion, answer PASS.

Reply with JSON only, on one line, in exactly this form:
{"verdict": "PASS" or "FAIL", "reason": "<one short sentence>"}

HTML:
```html
<!DOCTYPE html>
<html lang="en">
<head>
	<title>Test page</title>
</head>
<body>
	<a href="#desc">More</a>
	
	<p id="desc">This product consists of several web pages.</p>
</body>
</html>
```


============================== CONTEXT PROMPT ==============================
[system]
You are an expert web accessibility auditor. You evaluate HTML against WCAG the way a trained human tester would: you judge whether text actually makes sense to a person using a screen reader in its context, not just whether an attribute exists.

[user]
Task: decide whether this HTML page passes or fails ONE accessibility requirement.

Requirement: WCAG 2.4.4 Link Purpose (In Context) (Level A)
What this check covers: This rule checks that the accessible name of a link together with its context describes its purpose.

Which elements it applies to:
This rule applies to any inheriting semantic `link` for which all the following is true:

- the link is included in the accessibility tree; and
- the link has a non-empty ("") accessible name.

What must be true for each of those elements:
The accessible name of each target element together with its programmatically determined link context describes the purpose of the link.

How to decide:
1. Find every element on the page that this check applies to. If there are none, the verdict is PASS.
2. For each one, read it together with its surrounding content (nearby text, headings, labels, list items, table headers, the page title and the language of the text), the way a screen-reader user would experience it.
3. If any applicable element does not meet the requirement, the verdict is FAIL. Otherwise PASS.
4. Ignore problems that are unrelated to this requirement.
Note: you cannot see images, audio or video; judge from the HTML, file names and surrounding text.

First think it through in at most 5 short sentences. Then, on the LAST line, give your answer as JSON only, in exactly this form:
{"verdict": "PASS" or "FAIL", "reason": "<one short sentence>"}

HTML:
```html
<!DOCTYPE html>
<html lang="en">
<head>
	<title>Test page</title>
</head>
<body>
	<a href="#desc">More</a>
	
	<p id="desc">This product consists of several web pages.</p>
</body>
</html>
```

Expected answer: FAIL (failed)
```
