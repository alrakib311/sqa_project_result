"""Turn results/raw_results.csv into the tables and figures for the Results section.

Positive class = FAIL (the page has the accessibility problem).
False positive = model says FAIL but the official answer is PASS.

Outputs (in results/):
  summary.md                     all tables as Markdown, ready to paste
  tables/overall_metrics.csv     accuracy, precision, recall, F1, FPR per model x prompt (mean and SD over runs)
  tables/reliability.csv         agreement across repeated runs, Fleiss' kappa
  tables/mcnemar.csv             is context-aware significantly better than basic? (per model)
  tables/per_rule_accuracy.csv   accuracy per WCAG rule
  tables/errors_for_discussion.csv  false positives / false negatives with the model's reason
  figures/overall_metrics.png
  figures/per_rule_accuracy.png
"""
import argparse
import glob
import textwrap
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import binomtest

PROMPT_NAMES = {"basic": "Basic", "context": "Context-aware"}
COLORS = {"basic": "#257de0", "context": "#f47230"}  # categorical slots 1 and 2


def short(model):
    """Display name for charts: drop the provider prefix (openai/, qwen/, ...)."""
    return model.split("/")[-1]


def confusion(df):
    y, p = df["binary_label"], df["prediction"]
    tp = int(((y == "FAIL") & (p == "FAIL")).sum()); fn = int(((y == "FAIL") & (p == "PASS")).sum())
    fp = int(((y == "PASS") & (p == "FAIL")).sum()); tn = int(((y == "PASS") & (p == "PASS")).sum())
    return tp, fp, tn, fn


def scores(tp, fp, tn, fn):
    n = tp + fp + tn + fn
    acc = (tp + tn) / n if n else np.nan
    prec = tp / (tp + fp) if tp + fp else np.nan
    rec = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * prec * rec / (prec + rec) if prec and rec and not np.isnan(prec + rec) else np.nan
    fpr = fp / (fp + tn) if fp + tn else np.nan
    return dict(accuracy=acc, precision=prec, recall=rec, f1=f1, fpr=fpr)


def fleiss_kappa(labels):
    """labels: array (n_cases, n_runs) of 'PASS'/'FAIL'."""
    n_cases, n_raters = labels.shape
    if n_cases == 0 or n_raters < 2:
        return np.nan
    counts = np.stack([(labels == c).sum(axis=1) for c in ("PASS", "FAIL")], axis=1)
    p_j = counts.sum(axis=0) / (n_cases * n_raters)
    P_i = ((counts ** 2).sum(axis=1) - n_raters) / (n_raters * (n_raters - 1))
    P_bar, P_e = P_i.mean(), (p_j ** 2).sum()
    return np.nan if P_e == 1 else (P_bar - P_e) / (1 - P_e)


def md_table(df, floatfmt="{:.3f}"):
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = [floatfmt.format(v) if isinstance(v, (float, np.floating)) and not np.isnan(v)
                 else ("–" if isinstance(v, (float, np.floating)) else str(v)) for v in r]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


AUTOMATED_TOOLS = ["Axe-core", "Alfa (fully automated)", "QualWeb", "Equal Access Accessibility Checker"]
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", nargs="+", default=["results/raw_*.csv"], help="one or more CSV files or patterns")
    ap.add_argument("--out", default="results")
    ap.add_argument("--include-mock", action="store_true", help="analyse simulated rows (pipeline test only)")
    ap.add_argument("--all", action="store_true",
                    help="analyse results/ and results_reliability/ (whichever exist)")
    args = ap.parse_args()
    if args.all:
        done = False
        for folder in ("results", "results_reliability"):
            if glob.glob(os.path.join(folder, "raw_*.csv")):
                print(f"\n##### {folder} #####")
                args.raw, args.out = [os.path.join(folder, "raw_*.csv")], folder
                run(args); done = True
        if not done:
            sys.exit("No results found yet in results/ or results_reliability/.")
    else:
        run(args)


def run(args):
    paths = sorted({p for pat in args.raw for p in (glob.glob(pat) or ([pat] if os.path.exists(pat) else []))})
    if not paths:
        sys.exit(f"No result files match {args.raw}")
    raw = pd.concat([pd.read_csv(p, dtype={"run": str}, keep_default_na=False) for p in paths], ignore_index=True)
    simulated = raw["model"].str.startswith("MOCK")
    if simulated.any() and not args.include_mock:
        raw = raw[~simulated]
    if raw.empty:
        sys.exit("No rows to analyse (mock rows are skipped unless --include-mock).")
    is_sim = bool(raw["model"].str.startswith("MOCK").any())
    banner = "SIMULATED DATA (mock mode): NOT REAL RESULTS. " if is_sim else ""

    raw = raw.drop_duplicates(["model", "prompt_type", "case_id", "run"], keep="last")
    n_err = int((raw["prediction"] == "ERROR").sum())
    raw = raw[raw["prediction"] != "ERROR"]
    if raw.empty:
        print(f"No successful answers to analyse yet ({n_err} failed requests). "
              "Read the ERROR lines above, fix the cause, and run the task again.")
        return
    os.makedirs(f"{args.out}/tables", exist_ok=True); os.makedirs(f"{args.out}/figures", exist_ok=True)

    models = sorted(dict.fromkeys(raw["model"]))
    prompts = [p for p in ("basic", "context") if p in set(raw["prompt_type"])]

    # 1. Overall metrics: per run, then mean and SD across runs
    rows = []
    for m in models:
        for pt in prompts:
            g = raw[(raw.model == m) & (raw.prompt_type == pt)]
            parsed = g[g.prediction.isin(["PASS", "FAIL"])]
            per_run = [scores(*confusion(gr)) for _, gr in parsed.groupby("run")]
            pooled = confusion(parsed)
            row = {"model": m, "prompt": PROMPT_NAMES.get(pt, pt), "_pt": pt,
                   "cases": g.case_id.nunique(), "runs": g.run.nunique(),
                   "unparsed_%": 100 * (g.prediction == "UNPARSED").mean()}
            for k in ("accuracy", "precision", "recall", "f1", "fpr"):
                vals = np.array([s[k] for s in per_run], dtype=float)
                row[k] = np.nanmean(vals) if len(vals) else np.nan
                row[k + "_sd"] = np.nanstd(vals, ddof=1) if len(vals) > 1 else np.nan
            row.update(dict(zip(["TP", "FP", "TN", "FN"], pooled)))
            rows.append(row)
    overall = pd.DataFrame(rows)
    overall.drop(columns="_pt").to_csv(f"{args.out}/tables/overall_metrics.csv", index=False)

    # 2. Majority vote per case, reliability across runs
    rel_rows, maj = [], {}
    for m in models:
        for pt in prompts:
            g = raw[(raw.model == m) & (raw.prompt_type == pt)]
            wide = g.pivot_table(index="case_id", columns="run", values="prediction", aggfunc="first")
            full = wide.dropna()
            full = full[full.isin(["PASS", "FAIL"]).all(axis=1)]
            agree = (full.nunique(axis=1) == 1).mean() * 100 if len(full) else np.nan
            kappa = fleiss_kappa(full.to_numpy()) if len(full) else np.nan
            votes = g[g.prediction.isin(["PASS", "FAIL"])].groupby("case_id")["prediction"].agg(
                lambda s: "FAIL" if (s == "FAIL").sum() > (s == "PASS").sum() else
                ("PASS" if (s == "PASS").sum() > (s == "FAIL").sum() else "TIE"))
            truth = g.drop_duplicates("case_id").set_index("case_id")["binary_label"]
            maj[(m, pt)] = pd.DataFrame({"vote": votes, "truth": truth.reindex(votes.index)})
            mv = maj[(m, pt)]
            mv_scores = scores(*confusion(mv.rename(columns={"vote": "prediction", "truth": "binary_label"})))
            rel_rows.append({"model": m, "prompt": PROMPT_NAMES.get(pt, pt),
                             "cases_all_runs_agree_%": agree, "fleiss_kappa": kappa,
                             "majority_vote_accuracy": mv_scores["accuracy"],
                             "majority_vote_fpr": mv_scores["fpr"]})
    reliability = pd.DataFrame(rel_rows)
    if raw.run.nunique() > 1:  # agreement across runs only means something with repeated runs
        reliability.to_csv(f"{args.out}/tables/reliability.csv", index=False)

    # 3. McNemar exact test: basic vs context-aware, majority-vote correctness, paired by case
    mc_rows = []
    if len(prompts) == 2:
        for m in models:
            a, b = maj[(m, "basic")], maj[(m, "context")]
            common = a.index.intersection(b.index)
            ca = a.loc[common, "vote"] == a.loc[common, "truth"]
            cb = b.loc[common, "vote"] == b.loc[common, "truth"]
            only_basic, only_ctx = int((ca & ~cb).sum()), int((~ca & cb).sum())
            p = binomtest(min(only_basic, only_ctx), only_basic + only_ctx, 0.5).pvalue if only_basic + only_ctx else np.nan
            mc_rows.append({"model": m, "cases": len(common), "basic_right_context_wrong": only_basic,
                            "context_right_basic_wrong": only_ctx, "p_value": p,
                            "significant_at_0.05": "yes" if p < 0.05 else "no"})
    mcnemar = pd.DataFrame(mc_rows)
    mcnemar.to_csv(f"{args.out}/tables/mcnemar.csv", index=False)

    # 4. Per-rule accuracy (all runs pooled)
    parsed_all = raw[raw.prediction.isin(["PASS", "FAIL"])].copy()
    parsed_all["correct"] = parsed_all.prediction == parsed_all.binary_label
    names = pd.read_csv(os.path.join(HERE, "ACT_context_dataset", "index.csv"))
    names = names.drop_duplicates("rule_id").set_index("rule_id")[["rule_name", "wcag_sc"]]
    per_rule = (parsed_all.groupby(["rule_id", "model", "prompt_type"])["correct"].mean().unstack(["model", "prompt_type"]))
    per_rule.columns = [f"{m} ({PROMPT_NAMES.get(p, p)})" for m, p in per_rule.columns]
    per_rule = names.join(per_rule, how="right").reset_index()
    per_rule.to_csv(f"{args.out}/tables/per_rule_accuracy.csv", index=False)

    # 5. Errors for the discussion section
    errs = parsed_all[~parsed_all.correct].copy()
    errs["error_type"] = np.where(errs.prediction == "FAIL", "false positive", "false negative")
    errs[["model", "prompt_type", "case_id", "rule_id", "run", "binary_label", "prediction", "error_type", "reason"]] \
        .sort_values(["model", "prompt_type", "error_type", "rule_id"]) \
        .to_csv(f"{args.out}/tables/errors_for_discussion.csv", index=False)

    # 5b. Baseline: existing automated tools on exactly the same cases (W3C ACT implementation reports)
    tools_path = os.path.join(HERE, "ACT_context_dataset", "tool_case_outcomes.csv")
    tool_rows = []
    if os.path.exists(tools_path):
        tc = pd.read_csv(tools_path)
        tc = tc[tc.tool.isin(AUTOMATED_TOOLS) & tc.case_id.isin(set(raw.case_id))]
        for tool, g in tc.groupby("tool", sort=False):
            tp, fp, tn, fn = confusion(g)
            sc = scores(tp, fp, tn, fn)
            flagged = g.tool_outcomes.str.contains("cantTell")
            fails_flagged = int((flagged & (g.binary_label == "FAIL")).sum())
            tool_rows.append({"tool": tool, "version": g.tool_version.iloc[0], "cases": len(g),
                              "problems_detected": f"{tp} of {tp + fn}", **{k: sc[k] for k in
                              ("accuracy", "precision", "recall", "f1", "fpr")},
                              "flagged_for_manual_review": int(flagged.sum()),
                              "problems_among_flagged": fails_flagged,
                              "recall_if_flags_reviewed": (tp + fails_flagged) / (tp + fn) if tp + fn else np.nan})
    tools_df = pd.DataFrame(tool_rows)
    breakdown = pd.DataFrame()
    if not tools_df.empty:
        tools_df.to_csv(f"{args.out}/tables/tool_baseline.csv", index=False)
        # what each tool did with the cases that really contain a problem
        def outcome(o):
            if o == "no result":
                return "no check for this rule"
            if "failed" in o:
                return "reported a violation"
            if "cantTell" in o:
                return "deferred to manual review"
            return "passed / not applicable"
        f = tc[tc.binary_label == "FAIL"].copy()
        f["outcome"] = f.tool_outcomes.map(outcome)
        cols = ["no check for this rule", "deferred to manual review", "passed / not applicable", "reported a violation"]
        breakdown = (pd.crosstab(f.tool, f.outcome).reindex(columns=cols, fill_value=0)
                     .reindex([t for t in AUTOMATED_TOOLS if t in set(f.tool)]).reset_index())
        breakdown.to_csv(f"{args.out}/tables/tool_outcomes_on_failures.csv", index=False)

    # 5c. Human review workload: items a person must check vs problems found (perfect reviewer assumed)
    work_rows = []
    total_fail = int((raw.drop_duplicates("case_id").binary_label == "FAIL").sum())
    for r in tool_rows:
        found = int(r["problems_detected"].split(" of ")[0]) + r["problems_among_flagged"]
        work_rows.append({"approach": f"{r['tool']} + person reviews what it flags",
                          "items_to_check": r["flagged_for_manual_review"],
                          "problems_found": f"{found} of {total_fail}",
                          "recall": found / total_fail if total_fail else np.nan})
    for m in models:
        for pt in prompts:
            g = raw[(raw.model == m) & (raw.prompt_type == pt) & raw.prediction.isin(["PASS", "FAIL"])]
            n_runs = max(g.run.nunique(), 1)
            flags = (g.prediction == "FAIL").sum() / n_runs
            tp_ = ((g.prediction == "FAIL") & (g.binary_label == "FAIL")).sum() / n_runs
            work_rows.append({"approach": f"{m} ({PROMPT_NAMES[pt]}) + person reviews what it flags",
                              "items_to_check": round(flags, 1), "problems_found": f"{tp_:.0f} of {total_fail}",
                              "recall": tp_ / total_fail if total_fail else np.nan})
    work_df = pd.DataFrame(work_rows)
    work_df.to_csv(f"{args.out}/tables/review_workload.csv", index=False)

    # 6. Figures
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#9c9c9c", "axes.labelcolor": "#333333",
                         "xtick.color": "#555555", "ytick.color": "#555555"})

    metrics = [("accuracy", "Accuracy (higher is better)"), ("f1", "F1 score (higher is better)"),
               ("fpr", "False-positive rate (lower is better)")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
    x = np.arange(len(models)); w = 0.36
    for ax, (k, title) in zip(axes, metrics):
        for i, pt in enumerate(prompts):
            d = overall[overall._pt == pt].set_index("model").reindex(models)
            pos = x + (i - (len(prompts) - 1) / 2) * (w + 0.02)
            bars = ax.bar(pos, d[k], w, color=COLORS[pt], label=PROMPT_NAMES[pt], zorder=2)
            if d[k + "_sd"].notna().any():
                ax.errorbar(pos, d[k], yerr=d[k + "_sd"].fillna(0), fmt="none", ecolor="#555555",
                            elinewidth=1, capsize=3, zorder=3)
            for b_, v, sd in zip(bars, d[k], d[k + "_sd"].fillna(0)):
                if not np.isnan(v):
                    ax.text(b_.get_x() + b_.get_width() / 2, v + sd + 0.02, f"{v:.2f}", ha="center",
                            va="bottom", fontsize=8.5, color="#333333")
        ax.set_title(title, fontsize=10.5, color="#222222")
        ax.set_xticks(x); ax.set_xticklabels([textwrap.fill(short(m), 14) for m in models], fontsize=9)
        ax.set_ylim(0, 1.18); ax.grid(axis="y", color="#e6e6e6", zorder=0)
    multi_run = overall["runs"].max() > 1
    axes[0].set_ylabel("Score (mean over runs, bars = SD)" if multi_run else "Score")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", ncol=2, frameon=False, fontsize=9)
    fig.suptitle((banner + "\n" if banner else "") + "Basic vs context-aware prompting", fontsize=12,
                 color="#b00020" if is_sim else "#222222", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(f"{args.out}/figures/overall_metrics.png", dpi=200)
    plt.close(fig)

    acc = parsed_all.groupby(["rule_id", "prompt_type"])["correct"].mean().unstack("prompt_type")
    acc = names.join(acc, how="right")
    acc["label"] = [textwrap.fill(f"{n} ({sc.replace(';', ', ')})", 42) for n, sc in zip(acc["rule_name"], acc["wcag_sc"].astype(str))]
    acc = acc.sort_values(prompts[-1])
    fig, ax = plt.subplots(figsize=(9, 0.55 * len(acc) + 1.8))
    y = np.arange(len(acc)); h = 0.38
    for i, pt in enumerate(prompts):
        ax.barh(y - (i - (len(prompts) - 1) / 2) * (h + 0.02), acc[pt], h, color=COLORS[pt],
                label=PROMPT_NAMES[pt], zorder=2)
    ax.set_yticks(y); ax.set_yticklabels(acc["label"], fontsize=8.5)
    ax.set_xlim(0, 1); ax.set_xlabel("Accuracy (all models and runs pooled)")
    ax.grid(axis="x", color="#e6e6e6", zorder=0)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=9)
    fig.suptitle((banner + "\n" if banner else "") + "Accuracy per WCAG rule", fontsize=11.5,
                 x=0.01, ha="left", color="#b00020" if is_sim else "#222222")
    fig.tight_layout()
    fig.savefig(f"{args.out}/figures/per_rule_accuracy.png", dpi=200)
    plt.close(fig)

    if not tools_df.empty:
        rows3 = [(t, r.recall, r.fpr, "#9c9c9c") for t, r in tools_df.set_index("tool").iterrows()]
        for m in models:
            for pt in prompts:
                g = parsed_all[(parsed_all.model == m) & (parsed_all.prompt_type == pt)]
                sc = scores(*confusion(g))
                rows3.append((f"{short(m)} ({PROMPT_NAMES[pt]})", sc["recall"], sc["fpr"], COLORS[pt]))
        labels = [textwrap.fill(r[0], 34) for r in rows3]
        fig, axes = plt.subplots(1, 2, figsize=(11, 0.5 * len(rows3) + 1.9), sharey=True)
        yy = np.arange(len(rows3))[::-1]
        for ax, k, title in ((axes[0], 1, "Real problems detected (recall, higher is better)"),
                             (axes[1], 2, "False alarms (false-positive rate, lower is better)")):
            vals = [r[k] for r in rows3]
            ax.barh(yy, vals, 0.62, color=[r[3] for r in rows3], zorder=2)
            for y_, v in zip(yy, vals):
                ax.text((0 if np.isnan(v) else v) + 0.015, y_, "–" if np.isnan(v) else f"{v:.2f}",
                        va="center", fontsize=8.5, color="#333333")
            ax.set_xlim(0, 1.08); ax.set_title(title, fontsize=10.5, loc="left", color="#222222")
            ax.grid(axis="x", color="#e6e6e6", zorder=0)
        axes[0].set_yticks(yy); axes[0].set_yticklabels(labels, fontsize=8.5)
        from matplotlib.patches import Patch
        fig.legend(handles=[Patch(color="#9c9c9c", label="Existing automated tool"),
                            Patch(color=COLORS["basic"], label="LLM, basic prompt"),
                            Patch(color=COLORS["context"], label="LLM, context-aware prompt")],
                   loc="upper right", ncol=3, frameon=False, fontsize=9)
        fig.suptitle((banner + "\n" if banner else "") + "Existing tools vs LLMs on the same test cases",
                     fontsize=12, x=0.01, ha="left", color="#b00020" if is_sim else "#222222")
        fig.tight_layout(rect=(0, 0, 1, 0.97))
        fig.savefig(f"{args.out}/figures/tools_vs_llms.png", dpi=200)
        plt.close(fig)

    # 7. Markdown summary
    show = overall.copy()
    for k in ("accuracy", "precision", "recall", "f1", "fpr"):
        show[k] = [f"{v:.3f} ± {s:.3f}" if not np.isnan(s) else (f"{v:.3f}" if not np.isnan(v) else "–")
                   for v, s in zip(show[k], show[k + "_sd"])]
    show = show[["model", "prompt", "cases", "runs", "accuracy", "precision", "recall", "f1", "fpr",
                 "TP", "FP", "TN", "FN", "unparsed_%"]].rename(columns={"fpr": "false-positive rate"})
    lines = []
    if is_sim:
        lines += ["> **SIMULATED DATA (mock mode). These numbers are fake and must not be reported.**", ""]
    lines += ["# Results summary", "",
              f"Answers analysed: {len(raw)} ({n_err} failed requests excluded). "
              "Positive class = FAIL (accessibility problem present). Values are mean ± SD over repeated runs.", "",
              *(["## Table 0. Existing automated tools on the same cases", "",
                 "From the W3C ACT implementation reports (each tool's published results on these exact test cases). "
                 "'Flagged for manual review' = the tool could not decide (cantTell), counted as not detected.", "",
                 md_table(tools_df.rename(columns={"fpr": "false-positive rate"})), "",
                 "What the tools did with the cases that contain a real violation:", "",
                 md_table(breakdown), "",
                 "Fully automated tools do not implement these context-dependent rules by design; they report nothing "
                 "or defer the item to manual review. Their 0% recall is therefore a coverage gap (the gap this study "
                 "addresses), not a measured error rate. Their accuracy of about 0.70 only reflects that 70% of the "
                 "cases pass.", "",
                 "## Table 0b. Human review workload (assumes a person reviews every flagged item correctly)", "",
                 "Fair comparison: an automated tool plus a person who checks everything the tool flags, versus an LLM "
                 "plus a person who checks everything the LLM flags. Checking all cases by hand finds 100% but means "
                 "reviewing every case.", "",
                 md_table(work_df, "{:.2f}"), ""] if not tools_df.empty else []),
              "## Table 1. Detection performance", "", md_table(show, "{:.1f}"), "",
              *(["## Table 2. Reliability across repeated runs", "", md_table(reliability), "",
                 "Fleiss' kappa: below 0.20 slight, 0.21–0.40 fair, 0.41–0.60 moderate, 0.61–0.80 substantial, "
                 "above 0.80 almost perfect agreement.", ""] if overall["runs"].max() > 1 else
                ["(Reliability needs repeated runs: see results_reliability/summary.md.)", ""])]
    if not mcnemar.empty:
        lines += ["## Table 3. Basic vs context-aware (exact McNemar test, majority vote per case)", "",
                  md_table(mcnemar, "{:.4f}"), ""]
    lines += ["## Table 4. Accuracy per rule", "", md_table(per_rule.round(3)), "",
              "Figures: figures/overall_metrics.png, figures/per_rule_accuracy.png, figures/tools_vs_llms.png", ""]
    with open(f"{args.out}/summary.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines[:12]))
    print(f"\nWrote tables, figures and summary.md to {args.out}/")


if __name__ == "__main__":
    main()
