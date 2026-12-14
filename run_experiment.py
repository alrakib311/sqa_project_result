"""Run the basic vs context-aware prompting experiment.

Sends every test case to one or more LLMs with both prompt types, several times,
and appends one row per answer to results/raw_results.csv. Nothing is trained.

Works with any OpenAI-compatible API (OpenAI, Groq, OpenRouter, Google Gemini's
OpenAI endpoint, a local Ollama server, ...). See README.md for examples.

Safe to stop and restart: answers already saved are skipped.
"""
import argparse
import csv
import itertools
import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from prompts import PROMPTS, parse_verdict

FIELDS = ["timestamp", "model", "prompt_type", "case_id", "rule_id", "run", "expected",
          "binary_label", "prediction", "reason", "raw_response", "latency_s",
          "prompt_tokens", "completion_tokens", "temperature", "reasoning", "error"]


def load_cases(data_dir, include_media, rules, pilot, seed):
    with open(os.path.join(data_dir, "index.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not include_media:
        rows = [r for r in rows if r["needs_image_or_media"] == "no"]
    if rules:
        rows = [r for r in rows if r["rule_id"] in rules]
    if pilot:
        rng = random.Random(seed)
        picked = []
        for i, rid in enumerate(sorted({r["rule_id"] for r in rows})):
            fails = [r for r in rows if r["rule_id"] == rid and r["binary_label"] == "FAIL"]
            passes = [r for r in rows if r["rule_id"] == rid and r["binary_label"] == "PASS"]
            rng.shuffle(fails); rng.shuffle(passes)
            want_fail = (pilot + 1) // 2 if i % 2 == 0 else pilot // 2  # alternate so odd N stays balanced
            k_fail = min(len(fails), want_fail)
            picked += fails[:k_fail] + passes[:pilot - k_fail]
        rows = picked
    for r in rows:
        with open(os.path.join(data_dir, r["llm_input_file"]), encoding="utf-8") as f:
            r["html"] = f.read()
    return rows


def done_keys(path):
    keys = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["prediction"] != "ERROR":
                    keys.add((r["model"], r["prompt_type"], r["case_id"], r["run"]))
    return keys


def make_client(args):
    from openai import OpenAI  # pip install openai
    key = args.api_key or os.environ.get(args.api_key_env)
    if not key:
        if args.base_url and ("localhost" in args.base_url or "127.0.0.1" in args.base_url):
            key = "not-needed"
        else:
            import getpass
            key = getpass.getpass(f"Paste your API key (hidden, not saved; or set {args.api_key_env}): ").strip()
    return OpenAI(base_url=args.base_url, api_key=key, timeout=args.timeout, max_retries=0)


NO_REASONING_PARAM = set()  # models that rejected reasoning_effort
EXHAUSTED = {}  # model -> provider message, for models that hit a per-day limit in this session
COOLDOWN = {}  # model -> time before which no request is sent (set from the provider's "try again in")
COOL_LOCK = threading.Lock()


def retry_after_seconds(msg):
    """Read 'Please try again in 12.2s' / '7m12.4s' / '450ms' from a rate-limit message."""
    m = re.search(r"try again in\s+(?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)s)?(?:([\d.]+)ms)?", msg)
    if not m or not any(m.groups()):
        return None
    h, mi, sec, ms = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(sec or 0) + float(ms or 0) / 1000


def reasoning_for(model, setting):
    if setting == "default" or model in NO_REASONING_PARAM:
        return None
    if setting in ("low", "none"):
        return setting
    m = model.lower()
    if "gpt-oss" in m:
        return "low"
    if "qwen" in m:
        return "none"
    return None


def call_model(client, model, messages, args):
    kwargs = dict(model=model, messages=messages, temperature=args.temperature)
    if args.max_tokens:
        kwargs["max_tokens"] = args.max_tokens
    extra = json.loads(args.extra_body) if args.extra_body else {}
    effort = reasoning_for(model, args.reasoning)
    if effort and "reasoning_effort" not in extra:
        extra["reasoning_effort"] = effort
    if extra:
        kwargs["extra_body"] = extra
    t0 = time.time()
    resp = client.chat.completions.create(**kwargs)
    text = resp.choices[0].message.content or ""
    usage = getattr(resp, "usage", None)
    return (text, time.time() - t0,
            getattr(usage, "prompt_tokens", "") if usage else "",
            getattr(usage, "completion_tokens", "") if usage else "")


def mock_call(case, prompt_type, rng):
    """SIMULATED answers, only for testing the pipeline. Never report these."""
    p_correct = 0.72 if prompt_type == "basic" else 0.84
    truth = case["binary_label"]
    verdict = truth if rng.random() < p_correct else ("PASS" if truth == "FAIL" else "FAIL")
    return (json.dumps({"verdict": verdict, "reason": "SIMULATED answer (mock mode)"}),
            0.0, "", "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="ACT_context_dataset")
    ap.add_argument("--out", default="results/raw_results.csv")
    ap.add_argument("--base-url", default=None, help="OpenAI-compatible endpoint, e.g. https://api.groq.com/openai/v1")
    ap.add_argument("--api-key-env", default="OPENAI_API_KEY", help="name of the env variable holding the key")
    ap.add_argument("--api-key", default=None, help="key itself (prefer --api-key-env)")
    ap.add_argument("--model", action="append", default=[],
                    help="model ID; repeat, or give several separated by commas")
    ap.add_argument("--reasoning", default="auto", choices=["auto", "low", "none", "default"],
                    help="thinking setting: auto = low for gpt-oss models, none for Qwen, provider default otherwise")
    ap.add_argument("--prompts", default="basic,context")
    ap.add_argument("--runs", type=int, default=3, help="repeats per case, used to measure reliability")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-tokens", type=int, default=0,
                    help="cap on answer length; 0 = provider default (safer for models that 'think')")
    ap.add_argument("--extra-body", default="",
                    help='provider-specific JSON options, e.g. \'{"reasoning_effort": "low"}\'')
    ap.add_argument("--include-media", action="store_true", help="also use the 40 cases that need images/media")
    ap.add_argument("--rules", default="", help="comma-separated rule IDs to keep (default: all)")
    ap.add_argument("--pilot", type=int, default=0, help="only N cases per rule (half FAIL), for a quick trial")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=4, help="parallel requests")
    ap.add_argument("--sleep", type=float, default=0.0, help="pause after each request (rate limits)")
    ap.add_argument("--timeout", type=float, default=120)
    ap.add_argument("--retries", type=int, default=5)
    ap.add_argument("--mock", action="store_true", help="no API calls; fake answers to test the pipeline")
    ap.add_argument("--print-prompts", metavar="CASE_ID", help="print both prompts for one case and exit")
    ap.add_argument("--analyze-after", action="store_true", help="run analyze_results.py on the output when done")
    ap.add_argument("--reuse-from", default="",
                    help="copy matching answers (same model, prompt, case, run) from this results file first")
    args = ap.parse_args()

    with open(os.path.join(args.data, "rules_context.json"), encoding="utf-8") as f:
        rules_ctx = json.load(f)
    rules = {r.strip() for r in args.rules.split(",") if r.strip()}
    cases = load_cases(args.data, args.include_media or bool(args.print_prompts), rules, args.pilot, args.seed)
    prompt_types = [p.strip() for p in args.prompts.split(",") if p.strip()]

    if args.print_prompts:
        case = next((c for c in cases if c["case_id"] == args.print_prompts), None)
        if not case:
            sys.exit(f"case {args.print_prompts} not found")
        for pt in prompt_types:
            print(f"\n{'=' * 30} {pt.upper()} PROMPT {'=' * 30}")
            for m in PROMPTS[pt](rules_ctx[case["rule_id"]], case["html"]):
                print(f"[{m['role']}]\n{m['content']}\n")
        print(f"Expected answer: {case['binary_label']} ({case['expected']})")
        return

    args.model = [m.strip() for item in args.model for m in item.split(",") if m.strip()]
    looks_like_key = [m for m in args.model if re.match(r"^(gsk_|sk-|sk_|AIza|xai-|or-)", m)
                      or (len(m) > 35 and "/" not in m and not re.search(r"[.:]", m))]
    if looks_like_key:
        sys.exit("STOPPED: one of the model IDs looks like an API key, not a model name.\n"
                 "Run the task again: paste the key ONLY in the box that says 'Paste your API key',\n"
                 "and press Enter in the model box to keep the suggested model IDs.\n"
                 "Because the key was typed in the wrong place, delete it in your provider's console and create a new one.")
    if args.mock:
        args.model = [f"MOCK-{m}" for m in args.model] or ["MOCK-simulated"]
    if not args.model:
        sys.exit("give at least one --model (or use --mock)")
    client = None if args.mock else make_client(args)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    if args.reuse_from and os.path.exists(args.reuse_from):
        wanted = {(m, pt, c["case_id"], str(r)) for m in args.model for pt in prompt_types
                  for c in cases for r in range(1, args.runs + 1)}
        have = done_keys(args.out)
        with open(args.reuse_from, encoding="utf-8") as f:
            src = [r for r in csv.DictReader(f) if r["prediction"] != "ERROR"
                   and (r["model"], r["prompt_type"], r["case_id"], r["run"]) in wanted - have]
        if src:
            new_file = not os.path.exists(args.out)
            with open(args.out, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
                if new_file:
                    w.writeheader()
                w.writerows(src)
            print(f"Reused {len(src)} answers from {args.reuse_from}.")
    done = done_keys(args.out)
    per_model = [[(m, pt, c, run) for run in range(1, args.runs + 1) for c in cases for pt in prompt_types
                  if (m, pt, c["case_id"], str(run)) not in done] for m in args.model]
    # interleave models so parallel requests go to different models (separate rate limits)
    jobs = [j for group in itertools.zip_longest(*per_model) for j in group if j is not None]
    total = len(cases) * len(prompt_types) * len(args.model) * args.runs
    print(f"{len(cases)} cases x {len(prompt_types)} prompts x {len(args.model)} models x {args.runs} runs "
          f"= {total} answers; {total - len(jobs)} already saved; {len(jobs)} to go.")
    if args.mock:
        print("MOCK MODE: answers are simulated. Use only to test the scripts, never in the report.")
    if not jobs:
        if args.analyze_after:
            analyze(args)
        return

    new_file = not os.path.exists(args.out)
    fh = open(args.out, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(fh, fieldnames=FIELDS)
    if new_file:
        writer.writeheader()
    lock = threading.Lock()
    rng = random.Random(args.seed)
    counter = {"n": 0, "err": 0, "t0": time.time()}

    def work(job):
        model, pt, case, run = job
        if model in EXHAUSTED:
            return None  # skipped; it will be sent next time the command is run
        messages = PROMPTS[pt](rules_ctx[case["rule_id"]], case["html"])
        text, lat, ptok, ctok, err = "", 0.0, "", "", ""
        attempt, waits = 0, 0
        while attempt < args.retries:
            with COOL_LOCK:
                pause = COOLDOWN.get(model, 0) - time.time()
            if pause > 0:
                time.sleep(pause + random.random())
            try:
                if args.mock:
                    with lock:
                        text, lat, ptok, ctok = mock_call(case, pt, rng)
                else:
                    text, lat, ptok, ctok = call_model(client, model, messages, args)
                err = ""
                break
            except Exception as e:  # rate limit, timeout, server error...
                err = f"{type(e).__name__}: {e}"[:300]
                attempt += 1
                if "reasoning" in str(e).lower() and getattr(e, "status_code", None) == 400 \
                        and model not in NO_REASONING_PARAM:
                    NO_REASONING_PARAM.add(model)  # provider does not accept it: retry without
                    print(f"  note: {model} does not accept the reasoning setting; using its default.", flush=True)
                    continue
                if getattr(e, "status_code", None) in (400, 401, 403, 404):
                    break  # will not fix itself by retrying
                if getattr(e, "status_code", None) == 429 and "per day" in str(e).lower():
                    if model not in EXHAUSTED:
                        EXHAUSTED[model] = str(e)[:400]
                        print(f"  DAILY LIMIT reached for {model}. Its remaining requests are skipped for now;\n"
                              f"  run the same task again later (the provider says when): {str(e)[:300]}", flush=True)
                    return None
                wait = retry_after_seconds(str(e)) if getattr(e, "status_code", None) == 429 else None
                if wait is not None and waits < 30:
                    # per-minute limit: pause this model for as long as the provider asks, then retry
                    waits += 1
                    attempt -= 1  # waiting for a per-minute limit does not use up a retry
                    with COOL_LOCK:
                        COOLDOWN[model] = max(COOLDOWN.get(model, 0), time.time() + wait + 1.0)
                    continue
                time.sleep(min(60, 2 ** attempt * 2) + random.random())
        verdict, reason = ("ERROR", "") if err else parse_verdict(text)
        if args.sleep:
            time.sleep(args.sleep)
        return dict(timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"), model=model,
                    prompt_type=pt, case_id=case["case_id"], rule_id=case["rule_id"], run=run,
                    expected=case["expected"], binary_label=case["binary_label"], prediction=verdict,
                    reason=reason, raw_response=text, latency_s=round(lat, 2), prompt_tokens=ptok,
                    completion_tokens=ctok, temperature=args.temperature,
                    reasoning=reasoning_for(model, args.reasoning) or "default", error=err)

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = [ex.submit(work, j) for j in jobs]
        for fut in as_completed(futures):
            row = fut.result()
            if row is None:
                continue
            with lock:
                writer.writerow(row); fh.flush()
                counter["n"] += 1
                if row["prediction"] == "ERROR":
                    counter["err"] += 1
                    if counter["err"] <= 3:
                        print(f"  ERROR ({row['model']}): {row['error']}", flush=True)
                n = counter["n"]
                if n % max(20, len(jobs) // 20) == 0 or n == len(jobs):
                    el = time.time() - counter["t0"]
                    eta = el / n * (len(jobs) - n)
                    print(f"  {n}/{len(jobs)} done, {counter['err']} errors, "
                          f"elapsed {el / 60:.1f} min, about {eta / 60:.1f} min left", flush=True)
    fh.close()
    if EXHAUSTED:
        print(f"\nNot finished because of daily limits: {', '.join(EXHAUSTED)}. "
              "Run the same task again later; finished answers are kept and only the missing ones are sent.")
    if counter["err"]:
        print(f"{counter['err']} requests failed. Run the same command again to retry them.")
    print(f"Saved to {args.out}")
    if args.analyze_after:
        analyze(args)


def analyze(args):
    import subprocess
    here = os.path.dirname(os.path.abspath(__file__))
    cmd = [sys.executable, os.path.join(here, "analyze_results.py"), "--raw", args.out,
           "--out", os.path.dirname(args.out) or "."]
    if args.mock:
        cmd.append("--include-mock")
    print("\nAnalysing...")
    subprocess.run(cmd, check=False)


if __name__ == "__main__":
    main()
