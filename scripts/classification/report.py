"""HTML report for a tumor vs. normal classification project:
input -> feature selection -> classification (one section per model) -> clustering -> enrichment -> copy number.

Run through Snakemake (`script:` directive, rule `report`). Models, clustering methods and cutoffs come
from the project's config.yaml; every number is computed from the tables in results/.
"""
import os
import sys

import pandas as pd

# Shared report module: <repository>/scripts/html_report.py (this script lives in scripts/classification/).
sys.path.insert(0, os.path.join(snakemake.scriptdir, ".."))  # noqa: F821
from html_report import Report  # noqa: E402

inp, out, prm, cfg = snakemake.input, snakemake.output, snakemake.params, snakemake.config  # noqa: F821
NEG, POS = cfg["classes"]["negative"], cfg["classes"]["positive"]
P = "plots"
GROUP = cfg.get("group_name", "group")
FEAT = cfg.get("feature_name", "feature")
MODULES = cfg.get("modules", {})


def enabled(module):
    return MODULES.get(module, {}).get("enabled", False)


def read_tsv(path, **kw):
    try:
        return pd.read_csv(path, sep="\t", **kw)
    except (pd.errors.EmptyDataError, FileNotFoundError):
        return pd.DataFrame()


def by_stem(paths, suffix):
    """{id: path} for files named <id><suffix>."""
    return {os.path.basename(p)[: -len(suffix)]: p for p in paths if p.endswith(suffix)}


def describe_model(mcfg):
    n = mcfg["n_features"]
    feats = f"all {FEAT}s" if n == "all" else f"top {n} training-set BSS/WSS {FEAT}s"
    method = mcfg["method"]
    if method == "knn":
        return f"k-nearest neighbours, k = {mcfg['k']}, {feats} (z-scored with training statistics)"
    if method == "random_forest":
        bal = "class-balanced " if mcfg.get("balanced") else ""
        return f"{bal}random forest, {mcfg['ntree']} trees, {feats}"
    if method == "glmnet":
        a = mcfg["alpha"]
        kind = "LASSO" if a == 1 else ("ridge" if a == 0 else f"elastic net (alpha = {a})")
        bal = ", class-weighted" if mcfg.get("balanced") else ""
        return (f"{kind} logistic regression{bal}, penalty tuned by {GROUP}-grouped CV "
                f"({mcfg.get('s', 'lambda.1se')}), {feats}")
    if method == "svm":
        kernel = mcfg.get("kernel", "linear")
        bal = ", class-weighted" if mcfg.get("balanced", True) else ""
        return f"SVM, {kernel} kernel, cost = {mcfg.get('cost', 1)}{bal}, {feats}"
    if method == "pamr":
        bal = "class-balanced " if mcfg.get("balanced", True) else ""
        return f"{bal}nearest shrunken centroids, threshold tuned by {GROUP}-grouped CV, {feats}"
    if method == "xgboost":
        return (f"gradient-boosted trees, {mcfg.get('nrounds', 200)} rounds, depth {mcfg.get('max_depth', 3)}, "
                f"eta {mcfg.get('eta', 0.1)}, {feats}")
    if method == "dlda":
        return f"diagonal linear discriminant analysis, {mcfg.get('prior', 'balanced')} prior, {feats}"
    return f"{method}, {feats}"


samples = pd.read_csv(inp.samples)
split = pd.read_csv(inp.split)
top = read_tsv(inp.top_genes)
comparison = read_tsv(inp.comparison)
boot = read_tsv(inp.bootstrap)
pairwise = read_tsv(inp.pairwise)
errors = read_tsv(inp.errors)
features = pd.read_csv(inp.features)
baselines = read_tsv(inp.baselines)
baseline_scan = read_tsv(inp.baseline_scan)
reactome = read_tsv(inp.reactome) if enabled("enrichment") else pd.DataFrame()
enrich_sens = read_tsv(inp.enrichment_sensitivity) if enabled("enrichment") else pd.DataFrame()
cn = read_tsv(inp.copy_number) if enabled("copy_number") else pd.DataFrame()
repeated = read_tsv(inp.repeated_per_split) if enabled("repeated_splits") else pd.DataFrame()
repeated_summary = read_tsv(inp.repeated_summary) if enabled("repeated_splits") else pd.DataFrame()
composition = read_tsv(inp.composition_performance) if enabled("composition") else pd.DataFrame()
composition_axes = read_tsv(inp.composition_axes) if enabled("composition") else pd.DataFrame()
design_cov = read_tsv(inp.design_covariates) if enabled("design") else pd.DataFrame()
design_mixed = read_tsv(inp.design_mixed) if enabled("design") else pd.DataFrame()
confusion = by_stem(inp.confusion, "_confusion_matrix.tsv")
gene_tables = by_stem(inp.genes, "_genes.tsv")
contingency = by_stem(inp.contingency, "_contingency.tsv")
models = cfg["models"]

n_class = samples["class"].value_counts()
best = comparison.sort_values(["balanced_accuracy", "auc"], ascending=False).iloc[0]
tied = comparison[comparison["balanced_accuracy"] == best["balanced_accuracy"]]
n_top = cfg["feature_selection"]["n_top"]

# Largest discordance any pair shows, against the smallest discordance an exact McNemar test
# could call significant after Holm adjustment over every pair. When the first is below the
# second, no pair in this comparison could have reached significance, whatever the models do.
discordant_max = int((pairwise["only_a_correct"] + pairwise["only_b_correct"]).max()) if len(pairwise) else 0
discordant_needed = next(n for n in range(1, 10_000) if 2 * 0.5 ** n < 0.05 / max(len(pairwise), 1))

# Descriptive baselines (rule `baselines`), scored on the same test rows after the models were
# released. `single` is the best single feature; `scan_top` is the strictest counted threshold.
single = baselines[baselines["baseline"] == "best_single_feature"].iloc[0]
majority = baselines[baselines["baseline"] == "majority_class"].iloc[0]
scan_top = baseline_scan.sort_values("threshold", ascending=False).iloc[0]

r = Report(prm.title, subtitle=prm.subtitle, code_files=list(inp.code))
kpis = [
    (f"{len(samples):,}", "samples"),
    (f"{n_class.get(POS, 0):,} / {n_class.get(NEG, 0):,}", f"{POS} / {NEG}"),
    (len(models), "models compared"),
    (f"{best['balanced_accuracy']:.3f}",
     "highest balanced accuracy" + (f" ({len(tied)} models tied)" if len(tied) > 1 else f" ({best['model']})")),
]
if enabled("enrichment"):
    kpis.append((f"{len(reactome):,}", f"Reactome pathways (padj < {MODULES['enrichment']['padj_cutoff']})"))
r.kpis(kpis)

# ---- Summary --------------------------------------------------------------------------
n_wrong_all = int((errors["n_models_wrong"] == len(models)).sum()) if len(errors) else 0
r.h2("Summary")
r.md(f"""
* The highest test-set balanced accuracy is {best['balanced_accuracy']:.3f}, reached by
  {len(tied)} of the {len(models)} models: {', '.join(f"**{m}**" for m in sorted(tied['model']))}.
  No model is named best: the differences between the leading models are not significant.
* {int((pairwise["mcnemar_p_holm"] < 0.05).sum())} of {len(pairwise)} model pairs differ by McNemar after Holm adjustment.
  {int((pairwise["delong_p_holm"] < 0.05).sum())} differ by DeLong.
  **This test set cannot distinguish these models.** After Holm adjustment over {len(pairwise)} pairs,
  an exact McNemar test needs at least {discordant_needed} samples on which two models disagree,
  and the most any pair disagrees on here is {discordant_max}. A result of zero differing pairs was
  therefore fixed by the design, not found by the data.
* {n_wrong_all} of the {len(errors)} misclassified test samples are missed by every model.
* **The contrast is strong enough that one {FEAT} separates it.** {single['description']}
  reaches balanced accuracy {single['balanced_accuracy']:.3f} on the same test samples,
  against {best['balanced_accuracy']:.3f} for the leading models, and
  {int(scan_top['features_above']):,} of {int(scan_top['features_scanned']):,} {FEAT}s
  pass {scan_top['threshold']:.2f} on their own. The models are near the ceiling because the
  task is easy, not because of what they add.
""")

# ---- Data -----------------------------------------------------------------------------
r.h2("Data and design")
icfg = cfg["input"]
big, small = (POS, NEG) if n_class.get(POS, 0) >= n_class.get(NEG, 0) else (NEG, POS)
ratio = n_class.get(big, 0) / max(n_class.get(small, 1), 1)
r.md(cfg.get("description", ""))
r.md(f"""
| Input | Value |
|---|---|
| Format | `{icfg['format']}` |
| Transform | `{icfg.get('transform', 'none')}` |
| Samples | {len(samples):,} |
| {FEAT.capitalize()}s after the prepare step | {len(features):,} |
| {GROUP.capitalize()}s | {samples['group'].nunique():,} |

The classes are {"imbalanced" if ratio >= 1.5 else "roughly balanced"}, with about {ratio:.1f} {big} per {small}.
Accuracy alone would mislead. Models are compared on sensitivity, specificity, balanced accuracy, MCC and AUC.
""")
by = [c for c in cfg.get("report", {}).get("sample_columns", []) if c in samples.columns] + ["class"]
r.table(samples.groupby(by).size().reset_index(name="samples"), f"Samples by {', '.join(by)}.")
steps = [
    f"**prepare**: reads the raw input with `inputs/{icfg['format']}.R`. It writes the expression matrix, sample table and {FEAT} table.",
    f"**split**: {GROUP}-level, stratified train/test split. {FEAT.capitalize()}s are ranked by BSS/WSS on the training set only.",
    "**feature_selection**: descriptive BSS/WSS ranking on the full cohort, and heatmap.",
    f"**classify / classify_with_genes**: one job per model in `config.yaml`. The code of each method is in `models/<method>.R`. Outputs are named after the model id. Methods with per-{FEAT} weights also write a {FEAT} table.",
    f"**compare_models**: metrics with {GROUP} bootstrap intervals, and pairwise McNemar and DeLong tests. It also plots ROC and calibration curves and lists misclassified samples.",
]
if enabled("clustering"):
    steps.append(f"**clustering**: one job per method, on the top full-cohort {FEAT}s. Methods: {', '.join(MODULES['clustering']['methods'])}.")
if enabled("enrichment"):
    steps.append(f"**enrichment**: Reactome over-representation of the top {FEAT}s.")
if enabled("copy_number"):
    steps.append("**copy_number**: per-sample copy-number alteration burden.")
r.md("**Pipeline**\n\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(steps, 1)))

# ---- Feature selection ------------------------------------------------------------------
r.h2("Feature selection")
up = int((top["log2_fold_change"] > 0).sum()) if len(top) else 0
r.md(f"""
**{up}** of the top {n_top} {FEAT}s are higher in {POS} samples. **{n_top - up}** are lower.

* The ranking uses BSS/WSS, the ratio of between-group to within-group sum of squares.
  The method is from Dudoit et al., 2002.
* **This ranking uses the {POS}/{NEG} labels of every sample, test samples included.**
  It is descriptive only. It feeds the heatmap, the clustering and the enrichment, so none of
  those three is independent of the labels, and the separation they show is expected by
  construction.
* The classifiers use a ranking computed on the training set only. No label of a test sample
  reaches any classifier.
""")
r.figure(f"{P}/feature_selection/heatmap_top_genes.png",
         f"Top {n_top} {FEAT}s. Columns: every {small} sample plus an equal number of random {big} samples. "
         "Values: row z-scores clipped to ±3, blue low and red high, as the key at the top left shows. "
         "Rows and columns are ordered by the `heatmap()` defaults: Euclidean distance and complete linkage. "
         f"{FEAT.capitalize()}s selected using the class labels; separation is expected by construction.")
cols = ["rank", "symbol", "bss_wss", "log2_fold_change"]
r.table(top[cols], f"Top {n_top} {FEAT}s on the full cohort. Positive log2FC = higher in {POS}.",
        max_rows=25, collapsed=True)

# ---- Classification -----------------------------------------------------------------------
r.h2("Classification")
sets = split.groupby(["set", "class"]).size().unstack(fill_value=0).reset_index()
if "set" in samples.columns:
    split_text = "The train/test split was predefined in the sample table."
else:
    split_text = (f"{GROUP.capitalize()}s were split {1 - cfg['split']['test_fraction']:.0%}/"
                  f"{cfg['split']['test_fraction']:.0%} into training and test sets, "
                  f"stratified by the presence of a {NEG} sample.")
r.md(f"""
{split_text}

* All samples of a {GROUP} fall on the same side.
* {FEAT.capitalize()} selection and standardization were fit on the training set.
""")
r.table(sets, "Samples per set.")
r.table(pd.DataFrame([{"model": m, "description": describe_model(c)} for m, c in models.items()]),
        "Models. Source: `models:` in config.yaml.")
ev = cfg["evaluation"]
level = f"{ev['ci_level']:.0%}"


def with_ci(model, metric, digits=3):
    row = boot[(boot["model"] == model) & (boot["metric"] == metric)].iloc[0]
    return f"{row['estimate']:.{digits}f} [{row['lower']:.{digits}f}, {row['upper']:.{digits}f}]"


# A bootstrap of a vector with no error returns the same value in every replicate, so its
# interval collapses to zero width. That is a property of the resampling, not certainty. The
# Wilson score interval is defined for k = n, and 04_classification.R already writes it for the
# two rates whose denominators are the class sizes, so it is read here and never recomputed.
def rates(model, digits=3):
    """Sensitivity and specificity with their Wilson intervals, from `model_comparison.tsv`."""
    row = comparison[comparison["model"] == model].iloc[0]
    def shown(name):
        return (f"{row[name]:.{digits}f} [{row[f'{name}_wilson_lower']:.{digits}f}, "
                f"{row[f'{name}_wilson_upper']:.{digits}f}]")
    return shown("sensitivity"), shown("specificity")


r.h3("Performance")
r.md(f"""
All metrics are on the test set, with **{POS}** as the positive class.

| Metric | Meaning |
|---|---|
| Sensitivity | Share of {POS} samples called correctly |
| Specificity | Share of {NEG} samples called correctly |
| Balanced accuracy | Mean of sensitivity and specificity |
| PPV | Share of {POS} calls that are correct |
| NPV | Share of {NEG} calls that are correct. It is the more fragile one when {NEG} samples are few |
| MCC | Matthews correlation, from all four cells of the confusion matrix. 1 is perfect, 0 is chance. Class imbalance does not inflate it |
| ROC AUC | Ranking quality of the scores |
| PR AUC, {NEG} | Area under the precision-recall curve for {NEG}, the rare class. Chance is its share of the test set, {(split.query("set == 'test'")["class"] == NEG).mean():.3f} |
| Brier score, log loss | Quality of the probabilities. Lower is better. Log loss clips them to [{ev['log_loss_eps']}, {1 - ev['log_loss_eps']}] |

* Intervals are {level} percentile intervals from {ev['bootstrap']:,} bootstrap resamples of test-set **{GROUP}s**.
* All samples of a {GROUP} stay together. Every model is evaluated on the same resamples.
* Sensitivity and specificity also have Wilson intervals in `model_comparison.tsv`.
""")
cols = ["model", "n_features", "sensitivity", "specificity", "balanced_accuracy", "ppv", "npv", "mcc",
        "auc", "pr_auc_negative", "brier", "log_loss"]
r.table(comparison[cols], f"Test-set performance. {POS} is the positive class.", digits=4)
ci_metrics = {"balanced_accuracy": "balanced accuracy", "mcc": "MCC", "auc": "ROC AUC",
              "npv": "NPV", "brier": "Brier score"}
r.table(pd.DataFrame([{"model": m, **{label: with_ci(m, k) for k, label in ci_metrics.items()}} for m in models]),
        f"Point estimate [{level} {GROUP} bootstrap interval].")
cm_first = read_tsv(confusion[next(iter(models))])
n_pos_test = int(cm_first[cm_first["actual"] == POS]["N"].sum())
n_neg_test = int(cm_first[cm_first["actual"] == NEG]["N"].sum())
r.table(pd.DataFrame([{"model": m, "sensitivity": rates(m)[0], "specificity": rates(m)[1]} for m in models]),
        f"Sensitivity and specificity with {level} Wilson score intervals, on {n_pos_test} {POS} and "
        f"{n_neg_test} {NEG} test samples. A model with no error on one class has an observed rate of "
        f"1.000, and the bootstrap interval for it collapses to zero width; the Wilson interval is the "
        f"honest statement of what {n_neg_test} samples can support.")
r.figure(f"{P}/classification/model_comparison.png",
         f"Test-set metrics per model with {level} {GROUP} bootstrap intervals. Every panel has "
         "its own zoomed x range, so a bar that looks long in one panel is not comparable with "
         "one in another; read the numbers in the table above for cross-metric comparison.")
# The ROC overlay is not shown: all twelve curves lie on the top left corner and on each
# other, so only the last drawn is visible. The AUC column of the table above, with its
# bootstrap interval, carries the same information and is readable.

r.h3("How hard is the task: descriptive baselines")
beats = comparison[comparison["balanced_accuracy"] < single["balanced_accuracy"]]
r.md(f"""
The comparison above has no floor, so "the models work" cannot be read from it. These
baselines supply the floor. **Every one of them is descriptive.** They were added on
2026-12-28 after a repository audit, they are scored on the same test {GROUP}s, and none
competed for selection or could change a published model. Each single-{FEAT} baseline picks
its direction and threshold on the training rows only.

* Calling every sample {POS}, the majority training class, gives balanced accuracy
  {majority['balanced_accuracy']:.3f} with {int(majority['errors'])} errors. That is the floor.
* **One {FEAT}, {single['description'].split('(')[1].split(')')[0]}, with one threshold reaches
  {single['balanced_accuracy']:.3f}** and makes {int(single['errors'])} errors of
  {int(single['test_samples'])}. It beats {len(beats)} of the {len(models)} models on balanced
  accuracy, although every model makes fewer errors: a single threshold trades errors on the
  large class for errors on the small one, and balanced accuracy rewards that trade.
* {int(scan_top['features_above']):,} of {int(scan_top['features_scanned']):,} {FEAT}s reach
  {scan_top['threshold']:.2f} on their own.
* A marker score is not a model either. The {FEAT} sets below were written by hand from
  published tissue markers, never fitted, and the adipose score alone separates the classes
  well. {POS} and {NEG} tissue differ in composition as well as in state.
  {"The composition section below removes each of these axes and refits every model."
   if enabled("composition") else
   "Nothing in this analysis separates the two."}

None of this makes the released results wrong. It means the gap between no model and a tuned
model is small here, and that a high balanced accuracy on this contrast is not evidence that a
method is good.
""")
r.table(baselines[["baseline", "description", "features", "train_balanced_accuracy", "sensitivity",
                   "specificity", "balanced_accuracy", "accuracy", "errors", "test_samples"]],
        "Descriptive baselines on the test set. `train_balanced_accuracy` is the value the "
        "threshold was chosen by, on training rows only. Source: `results/baselines/baselines.tsv`.",
        digits=4)
r.table(baseline_scan, f"Single {FEAT}s reaching a given test balanced accuracy, each with its own "
        f"training-chosen threshold. Source: `results/baselines/single_feature_scan.tsv`. "
        f"The top 50 are listed in `top_single_features.tsv`.", digits=4)

if enabled("design"):
    r.h3("Is the separation technical? Processing covariates")
    bullets = []
    for _, c in design_cov.iterrows():
        m = design_mixed[design_mixed["covariate"] == c["covariate"]]
        bullets.append(
            f"* **{c['description']}.** {int(c['levels'])} levels, of which "
            f"{int(c['levels_positive_only'])} hold no {NEG} sample at all and carry "
            f"{int(c['positive_on_positive_only_levels']):,} {POS} samples; only "
            f"{int(c['levels_mixed'])} hold both classes. **Used alone as a classifier, with no "
            f"{FEAT} value whatsoever, it reaches balanced accuracy "
            f"{c['rule_balanced_accuracy']:.3f}** (ranking AUC {c['rule_auc']:.3f}) on the same "
            f"test samples. On the {int(m['mixed_samples'].iloc[0])} test samples that come "
            f"from levels holding both classes ({int(m['mixed_positive'].iloc[0])} {POS}, "
            f"{int(m['mixed_negative'].iloc[0])} {NEG}), where the covariate cannot tell the "
            f"classes apart, **the {len(m)} models keep "
            f"{m['mixed_balanced_accuracy'].min():.3f} to "
            f"{m['mixed_balanced_accuracy'].max():.3f}**, against "
            f"{m['balanced_accuracy'].min():.3f} to {m['balanced_accuracy'].max():.3f} on the "
            f"whole test set.")
    worst_drop = float((design_mixed["balanced_accuracy"]
                        - design_mixed["mixed_balanced_accuracy"]).max())
    r.md(f"""
The Limitations list the imbalance between class and processing covariates. This section
measures it, so the reader does not have to take either side of it on trust. Like the
baselines above, it is **descriptive**: it reads the predictions the models already wrote,
refits nothing, and was added on 2026-12-28 after a repository audit.

{chr(10).join(bullets)}

So the confounding is real and large enough to classify on its own, and it is still far below
every model. More to the point, taking it away changes almost nothing: over every model and
every covariate, the largest fall from the whole test set to the subset where the covariate
carries no information is {worst_drop:.3f} balanced accuracy. **The measured confounding does
not explain the result.** What this cannot rule out is a technical difference
that follows the tissue type itself rather than the batch, which no split of this cohort can
separate.
""")
    r.table(design_cov, "Each processing covariate used alone, with no expression value: how "
            "unbalanced its levels are, and what a rule that calls "
            f"{NEG} on every level that held a training {NEG} reaches on the test set. "
            "Source: `results/design/covariate_confounding.tsv`.", digits=4)
    r.table(design_mixed, "Every model scored again on the test samples whose covariate level "
            "holds both classes. Source: `results/design/mixed_level_models.tsv`.", digits=4)

if enabled("repeated_splits"):
    n_splits = int(repeated["seed"].nunique())
    tops = repeated.loc[repeated.groupby("seed")["balanced_accuracy"].idxmax(), "model"]
    at_top = tops.value_counts()
    released_best = float(best["balanced_accuracy"])
    inside = repeated[(repeated["balanced_accuracy"] >= released_best)]
    spread = repeated_summary.set_index("model")
    widest = spread["balanced_accuracy_max"] - spread["balanced_accuracy_min"]
    perfect = int(repeated["specificity"].eq(1).sum())
    r.h3(f"Does the split decide it? {n_splits} repeated splits")
    r.md(f"""
Everything above rests on **one** {GROUP}-level split, so none of its differences has a
sampling distribution behind it. This repeats the whole comparison on {n_splits} fresh splits
drawn the same way, ranking the {FEAT}s and fitting all {len(models)} models inside each one.
It is **descriptive**, added on 2026-12-29 after a repository audit, and the released split is
not among the replicates: every published number above is untouched.

* The leading model changes with the split. Over {n_splits} splits the top balanced accuracy
  is reached by {len(at_top)} different models, most often
  {", ".join(f"**{name}** ({count})" for name, count in at_top.head(3).items())}. No model
  holds the top place everywhere.
* Each model moves by itself: the widest range over the splits is
  {widest.max():.3f} balanced accuracy ({widest.idxmax()}) and the narrowest
  {widest.min():.3f} ({widest.idxmin()}). Median balanced accuracy runs from
  {spread["balanced_accuracy_median"].min():.3f} to
  {spread["balanced_accuracy_median"].max():.3f} across models, a span of
  {spread["balanced_accuracy_median"].max() - spread["balanced_accuracy_median"].min():.3f},
  which is smaller than the spread of several individual models.
* The released split is not unusual: {len(inside)} of the {len(repeated)} model-by-split
  results reach or beat the {released_best:.3f} reported above.
* Specificity is 1.000 in {perfect} of {len(repeated)} fits. A perfect specificity here is an
  ordinary outcome of having few {NEG} test samples, not a property of a model.

The reading is that this cohort and this task support a statement about the **task**, not a
ranking of methods. A difference of one or two test samples on one split does not survive
being drawn again.
""")
    r.figure(f"plots/repeated_splits/balanced_accuracy.png",
             f"Balanced accuracy of every model on {n_splits} fresh {GROUP}-level splits. One "
             "point is one split. The box is the median and quartiles over splits. Source: "
             "`results/repeated_splits/per_split.tsv`.")
    r.table(repeated_summary, f"Spread of every model over the {n_splits} splits. "
            "`perfect_specificity_splits` counts the splits where the model made no error on "
            f"the {NEG} samples. Source: `results/repeated_splits/summary.tsv`.", digits=4)

if enabled("composition"):
    adjusted = composition[composition["adjustment"] != "none"]
    # A model that calls every sample POS has specificity 0: it fell back to the majority rule
    # and its balanced accuracy is 0.5 by construction, so it is reported apart from the rest.
    degenerate = adjusted[adjusted["specificity"] == 0].sort_values(["model", "adjustment"])
    degenerate_auc = degenerate.groupby("model")["auc"].max().sort_values(ascending=False)
    healthy = adjusted[adjusted["specificity"] > 0]
    single_axis = adjusted[adjusted["axes_removed"] == 1].groupby("adjustment")["change"]
    worst_model = healthy.loc[healthy["change"].idxmin()]
    hardest = composition[composition["axes_removed"] == composition["axes_removed"].max()]
    hardest_name = str(hardest["adjustment"].iloc[0])
    hardest_ok = hardest[hardest["specificity"] > 0]
    axis_rank = composition_axes.sort_values("cohens_d", key=abs, ascending=False)
    strongest = axis_rank.iloc[0]
    score_rows = baselines[baselines["baseline"].isin(
        "marker_score_" + composition_axes["axis"])].sort_values("balanced_accuracy")
    loudest = score_rows.iloc[-1]
    r.h3("Is it composition? Removing a marker axis and refitting")
    r.md(f"""
Bulk tissue differs between the classes in **what it is made of** as well as in cell state, and
the hand-written {loudest["baseline"].replace("marker_score_", "")} marker score alone already
reaches {float(loudest["balanced_accuracy"]):.3f} balanced accuracy above, with nothing fitted.
This asks whether the separation survives without such an axis. Each
axis is scored as the mean z-score of its marker set, standardized on the training rows only;
every {FEAT} is then regressed on that score over the training rows and the **training**
coefficients residualize training and test alike; finally the BSS/WSS ranking is recomputed on
the adjusted training rows and all {len(models)} models are refitted with their released
settings and scored on the same test samples.

The `none` variant runs the same code with no adjustment, and the rule **stops** unless it
returns every released balanced accuracy and AUC exactly. That control is what makes the
differences below readable as an effect of the adjustment rather than of a second code path.

* **The separation is not reducible to these axes.** With all
  {int(hardest["axes_removed"].iloc[0])} axes removed at once (`{hardest_name}`), AUC still runs
  from {hardest_ok["auc"].min():.3f} to {hardest_ok["auc"].max():.3f} for
  {len(hardest_ok)} of the {len(models)} models, median {hardest["auc"].median():.3f}, and
  balanced accuracy from {hardest_ok["balanced_accuracy"].min():.3f} to
  {hardest_ok["balanced_accuracy"].max():.3f}.
* **It does cost something.** The worst change among the fits that stayed usable is
  {float(worst_model["change"]):+.3f} balanced accuracy ({worst_model["model"]} with
  `{worst_model["adjustment"]}` removed). Per axis the median change over the
  {len(models)} models is
  {", ".join(f"`{name}` {value:+.3f}" for name, value in single_axis.median().items())}.
* **{len(degenerate)} of the {len(adjusted)} adjusted fits degenerated**
  ({", ".join(f"{row.model} / {row.adjustment}" for row in degenerate.itertuples())}). Each
  calls every sample {POS}, which is the majority rule and gives balanced accuracy 0.500 by
  construction. That is a **fitting** outcome and not a merging of the classes. Their best AUC
  under the adjustment is
  {", ".join(f"**{name}** {value:.3f}" for name, value in degenerate_auc.items())}: a high
  value means the probabilities still rank the test samples almost perfectly and only the 0.5
  cut-off moved, a value at 0.5 means the penalized model is essentially empty and returns a
  constant probability. Both are in the table below and both are excluded from the ranges
  quoted here.
* The strongest axis by itself is **{strongest["axis"]}**, Cohen's d
  {float(strongest["cohens_d"]):+.2f} between the training classes and test AUC
  {float(strongest["test_auc"]):.3f} with nothing fitted.
* This is **not** a purity correction. A marker score is a crude proxy, the adjustment is
  linear, and no {FEAT} is orthogonal to composition: whatever part of the class difference is
  composition and is *not* linear in these markers stays in the data. Nor is it a model
  comparison: the adjusted fits reuse the released settings, which were chosen on the
  unadjusted data, so a model that falls here was not retuned for the new regime.
""")
    r.figure("plots/composition/balanced_accuracy.png",
             "Balanced accuracy of every model after each composition axis is regressed out of "
             "every " + FEAT + ". Grey triangles are the released, unadjusted fits, which the "
             "rule verifies against `results/classification/model_comparison.tsv`. A ringed "
             f"point is a fit that called every sample {POS}: its 0.500 is the majority rule "
             "by construction, and two such fits overlap at each ring. Source: "
             "`results/composition/performance.tsv`.")
    r.table(composition_axes.drop(columns=["symbols"]),
            "What each axis is before any model sees it: how far apart the training classes sit "
            "on the marker score, and what the raw score alone reaches on the test samples. "
            "Source: `results/composition/axis_summary.tsv`.", digits=4)
    r.table(composition[["adjustment", "model", "balanced_accuracy", "auc", "errors", "change"]],
            "Every model under every adjustment. `change` is the difference from the released, "
            "unadjusted fit of the same model. Source: `results/composition/performance.tsv`.",
            digits=4)

r.h3("Pairwise comparisons")
n_pairs = len(pairwise)
sig_m = int((pairwise["mcnemar_p_holm"] < 0.05).sum())
sig_d = int((pairwise["delong_p_holm"] < 0.05).sum())
r.md(f"""
After adjustment, **{sig_m}** of {n_pairs} pairs differ by McNemar and **{sig_d}** by DeLong.

* **Exact McNemar test**: do the errors of two models differ systematically?
  It uses only the samples where exactly one of the two is right.
* **DeLong test**: do the two AUCs differ? It accounts for their correlation.
* Every pair is compared on the same test samples. P-values are Holm-adjusted across the {n_pairs} pairs.
* **This comparison could not have found a difference.** After Holm adjustment over
  {n_pairs} pairs, an exact McNemar test needs at least {discordant_needed} discordant samples
  to reach p < 0.05, and the most any pair here disagrees on is {discordant_max}. The result
  "{sig_m} of {n_pairs}" is a consequence of the test-set size, not a finding about the models.
* Both tests treat every sample as independent. A few {GROUP}s contribute more than one
  sample, which this does not account for.
""")
top = pairwise.sort_values("mcnemar_p").head(15)[
    ["model_a", "model_b", "errors_a", "errors_b", "only_a_correct", "only_b_correct", "mcnemar_p",
     "mcnemar_p_holm", "auc_a", "auc_b", "delong_p", "delong_p_holm"]]
r.table(top, "The 15 pairs with the smallest McNemar p-values. All pairs are in `pairwise_tests.tsv`.",
        digits=4, collapsed=True)

r.h3("Calibration")
r.md(f"""
The plot shows the observed share of {POS} samples per bin of predicted P({POS}).
There are {ev['calibration_bins']} equal-width bins. A well-calibrated model lies on the diagonal.

* Most predictions fall in the two extreme bins. The middle bins hold few samples, as point size shows.
  A middle point built on one or two samples carries almost no information and should not be read
  as miscalibration. The Brier scores in the comparison table are the reliable summary.
""" + "".join(
    f"* `{name}` uses k = {opts['k']}, so its probabilities can only be multiples of 1/{opts['k']}.\n"
    for name, opts in models.items()
    if opts.get("method") == "knn" and isinstance(opts.get("k"), int) and opts["k"] <= 2
))
r.figure(f"{P}/classification/calibration.png", "Calibration of the predicted probabilities on the test set.")

r.h3("Misclassified samples")
if len(errors):
    always = errors[errors["n_models_wrong"] == len(models)]
    r.md(f"""
* **{len(errors)}** test samples are misclassified by at least one model.
* **{len(always)}** are misclassified by every model.

**Inference:** samples missed by every model may have a questionable label or composition.
A {POS} sample with a large share of normal tissue could be one such case, but nothing here
measures the composition of any sample, so this is a possibility and not a finding.
They need not show a weakness of any one model.
""")
    r.table(errors[["sample_id", "actual", "n_models_wrong", "models_wrong", "mean_prob_positive"]],
            "Test samples misclassified by at least one model.", digits=3)
    r.figure(f"{P}/classification/misclassified_samples.png",
             "Predictions of every model for the misclassified samples. Red = wrong.")
else:
    r.md("No test sample is misclassified by any model.")

for m, mcfg in models.items():
    r.h3(m)
    row = comparison[comparison["model"] == m].iloc[0]
    cm = read_tsv(confusion[m])
    fp = int(cm.query("actual == @NEG and predicted == @POS")["N"].sum())
    fn = int(cm.query("actual == @POS and predicted == @NEG")["N"].sum())
    r.md(f"""
* Model: {describe_model(mcfg)}.
* Balanced accuracy: **{with_ci(m, 'balanced_accuracy')}**.
* Sensitivity: **{rates(m)[0]}**. Specificity: **{rates(m)[1]}**. {level} Wilson intervals.
* MCC: **{with_ci(m, 'mcc')}**.
* AUC: **{row['auc']:.3f}**. Brier score: **{row['brier']:.4f}**.
* Errors: {fn} {POS} called {NEG}, and {fp} {NEG} called {POS}.
""" + ("* Predicted classes come from the Platt-scaled probability, not from the sign of the\n"
       "  class-weighted decision function. The two can disagree.\n"
       if mcfg["method"] == "svm" else ""))
    r.figure(f"{P}/classification/{m}_confusion_matrix.png", f"Confusion matrix of `{m}` on the test set.",
             width="420px", code=[f"method_{mcfg['method']}", "confusion_matrix"])
    if m in gene_tables:
        gt = read_tsv(gene_tables[m])
        r.md(f"{FEAT.capitalize()}s with a non-zero weight: **{len(gt)}**.")
        caveat = ""
        if mcfg["method"] == "random_forest":
            caveat = (" `importance()` scales by default, so the axis is the permutation drop divided by its"
                      " standard error, a z score, and not a decrease in accuracy. An accuracy decrease"
                      " cannot exceed 1; these values can.")
        elif "direction" in gt.columns:
            caveat = (f" The direction is the sign of the model weight given the other {FEAT}s."
                      f" It is not the direction of expression and it is not evidence of a biomarker.")
        r.figure(f"{P}/classification/{m}_genes.png",
                 f"Top {FEAT}s of `{m}` by absolute weight.{caveat}",
                 width="520px", code=["genes"])
        cols = [c for c in ["symbol", "weight", "direction"] if c in gt.columns]
        r.table(gt[cols], f"Per-{FEAT} weights of `{m}`.{caveat}", max_rows=20, collapsed=True, digits=4)

# ---- Clustering -----------------------------------------------------------------------------
if enabled("clustering"):
    r.h2("Clustering")
    r.md(f"""
    The clustering algorithm itself does not see the labels, with k = {MODULES['clustering']['k']}.
    **Its input does.** The z-scored top {n_top} full-cohort {FEAT}s were ranked by BSS/WSS,
    which is computed from the {POS}/{NEG} labels of every sample, test samples included.
    Recovering the two classes from the {FEAT}s that separate them best is expected by
    construction, so the agreement below is not independent evidence that the classes form
    natural groups. Selecting the input {FEAT}s without the labels, by variance, would be the
    test of that question, and it has not been run.

    Agreement is the share of samples whose cluster matches their class.
    It uses the best one-to-one mapping of clusters to classes.
    """)
    for method in MODULES["clustering"]["methods"]:
        ct = read_tsv(contingency[method])
        wide = ct.pivot(index="cluster", columns="class", values="N").fillna(0).astype(int)
        agree = None
        if wide.shape == (2, 2):
            d = wide.values
            agree = max(d[0, 0] + d[1, 1], d[0, 1] + d[1, 0]) / d.sum()
        r.h3(method)
        if agree is not None:
            r.md(f"Agreement with the {POS}/{NEG} labels: **{agree:.1%}**, "
                 f"on {FEAT}s selected using those same labels.")
        r.table(wide, f"`{method}` clusters vs. class.", index=True)
        r.figure(f"{P}/clustering/{method}_clusplot.png",
                 f"`{method}` clusters on the first two principal components. Colour is the true class and "
                 "point shape is the cluster; the legend names the majority class of each cluster, because "
                 "cluster numbers mean nothing across methods and the same shape can stand for opposite "
                 f"classes. {FEAT.capitalize()}s selected using the class labels; separation is expected "
                 "by construction.",
                 width="620px", code=["clusplot"])

# ---- Enrichment --------------------------------------------------------------------------------
if enabled("enrichment"):
    r.h2("Reactome enrichment")
    r.md(f"""
    **{len(reactome)}** Reactome pathways have adjusted p < {MODULES['enrichment']['padj_cutoff']}.

    * Test: over-representation of the top {n_top} {FEAT}s, with ReactomePA.
    * Universe: every measured {FEAT} with an Entrez id, **including {FEAT}s that are
      undetected across the whole cohort**.
    * Adjustment: Benjamini-Hochberg.
    * The input list was selected using the class labels on the full cohort. The enrichment
      describes that list; it is not an independent result.
    * Bulk {POS} and adjacent {NEG} tissue differ in cell composition as well as cell state.
      Nothing here adjusts for composition, so a pathway can reflect which cells are present
      rather than what they are doing.
    """)
    r.figure(f"{P}/enrichment/reactome_dotplot.png", "Top enriched Reactome pathways.")
    if len(reactome):
        r.table(reactome[["Description", "GeneRatio", "BgRatio", "p.adjust", "geneID"]],
                "Enriched Reactome pathways.", max_rows=30, collapsed=True)

    r.h3("Two choices decide this list")
    primary = enrich_sens.query("universe == 'all' and direction == 'both'").iloc[0]
    detected = enrich_sens.query("universe == 'detected' and direction == 'both'").iloc[0]
    up = enrich_sens.query("universe == 'all' and direction == 'up'").iloc[0]
    down = enrich_sens.query("universe == 'all' and direction == 'down'").iloc[0]
    share = MODULES["enrichment"].get("detected_min_fraction", 0.2)
    r.md(f"""
    The pathway list above is not a property of the data alone. It depends on the universe and
    on pooling the two directions, and both choices move it:

    * **Universe.** With every annotated {FEAT} as background,
      {int(primary['universe_size']):,} of them, the test returns
      **{int(primary['pathways'])}** pathways. Restricted to {FEAT}s detected above zero in at
      least {share:.0%} of samples, {int(detected['universe_size']):,} of them, it returns
      **{int(detected['pathways'])}**. Hundreds of {FEAT}s are zero in every sample, and an
      over-representation test counts them as measurable background either way.
    * **Direction.** The pooled list mixes both directions. Tested apart, the
      {int(up['features_tested'])} {FEAT}s higher in {POS} give **{int(up['pathways'])}**
      pathways and the {int(down['features_tested'])} lower in {POS} give
      **{int(down['pathways'])}**. The majority of the list therefore contributes nothing, and
      every pathway above comes from the minority that is higher in {POS}.

    Neither variant is presented as the right answer. The first row of the table below is the
    analysis above; the others say how far the result travels.
    """)
    r.table(enrich_sens.rename(columns={
                "universe": "Universe", "direction": "Direction",
                "universe_size": "Universe size", "features_tested": f"{FEAT.capitalize()}s tested",
                "pathways": "Pathways"}),
            f"Enriched Reactome pathways under each universe and direction, adjusted "
            f"p < {MODULES['enrichment']['padj_cutoff']}. Source: "
            f"`results/enrichment/reactome_sensitivity.tsv`; the pathways themselves are in "
            f"`reactome_variants.tsv`.")

# ---- Copy number ---------------------------------------------------------------------------------
if enabled("copy_number"):
    r.h2("Copy number")
    thr = MODULES["copy_number"]["gain_loss_threshold"]
    fga = cn.groupby("class")["frac_genome_altered"].agg(["count", "median"]).reset_index()
    fga.columns = ["class", "samples", "median fraction of genome altered"]
    cn_normal = cn[cn["class"] == NEG]
    cn_codes = cn_normal["type_code"].value_counts() if "type_code" in cn_normal.columns else None
    r.md(f"""
    * Data: somatic copy-number segments of {len(cn):,} samples, with germline CNVs removed.
    * Fraction of genome altered: share of the segmented genome with |log2 ratio| > {thr}.
    """ + ("" if cn_codes is None or not len(cn_codes) else
           f"    * {NEG} sample types here, by TCGA code: "
           + ", ".join(f"{int(code)} ({n})" for code, n in cn_codes.items())
           + f". These are not the same tissue as the {NEG} samples of the expression cohort.\n"))
    r.table(fga, "Copy-number alteration burden by class.")
    tissue_names = {10: "Blood normal", 11: "Solid tissue normal", 1: "Primary tumor", 6: "Metastasis"}
    sizes = ", ".join(
        f"{tissue_names.get(int(code), f'Type {int(code)}')} n = {n:,}"
        for code, n in cn["type_code"].value_counts().items()) if "type_code" in cn.columns else ""
    r.figure(f"{P}/copy_number/fraction_genome_altered.png",
             "Fraction of genome altered by tissue type. Each group carries its size on the "
             f"axis, because they differ by more than two orders of magnitude: {sizes}. A box "
             "drawn from a handful of samples looks as solid as one drawn from a thousand. "
             "Tumour types come first, then the two normal ones.")

# ---- Limitations ---------------------------------------------------------------------------------
# Both bullets below are derived, so a limitation cannot keep claiming something the report
# has since measured.
if enabled("repeated_splits"):
    split_limitation = (
        f"* Every model, table and figure above comes from one cohort and one "
        f"{GROUP}-level split, and there is no external validation set. The repeated-split "
        f"section is the only part of this report with a sampling distribution behind it: it "
        f"redraws the split {int(repeated['seed'].nunique())} times and shows that the ranking "
        f"of the models does not survive the redraw. Nothing else here carries that "
        f"uncertainty, so a difference quoted above is a difference on one split.")
else:
    split_limitation = (
        "* Results come from one cohort and one train/test split. There is no external "
        "validation set here. No number in this report has a sampling distribution over "
        "splits or seeds behind it.")

# The confounding bullet carries the measured numbers when the `design` module ran, so the
# limitation and the section above cannot drift apart.
if enabled("design"):
    worst = design_cov.sort_values("rule_balanced_accuracy", ascending=False).iloc[0]
    worst_mixed = design_mixed[design_mixed["covariate"] == worst["covariate"]]
    confounding_limitation = (
        f"* **Processing batch is confounded with class**, and the imbalance is measured above "
        f"rather than only described: {int(worst['levels_positive_only'])} of "
        f"{int(worst['levels'])} {worst['covariate'].replace('_', ' ')} levels hold no {NEG} "
        f"sample. Used alone, that covariate reaches balanced accuracy "
        f"{worst['rule_balanced_accuracy']:.3f}. On the test samples where it cannot separate "
        f"the classes the models keep "
        f"{worst_mixed['mixed_balanced_accuracy'].min():.3f} to "
        f"{worst_mixed['mixed_balanced_accuracy'].max():.3f}, so the confounding does not "
        f"explain the result. A technical difference that follows the tissue type itself is "
        f"not excluded by this and cannot be, in a cohort where every {NEG} sample is adjacent "
        f"tissue.")
else:
    confounding_limitation = (
        f"* **Processing batch may be confounded with class.** Nothing here measures it.")

# Same pattern for composition: with the module enabled the bullet carries what removing an
# axis actually cost, and it still says what the adjustment cannot do.
if enabled("composition"):
    hardest_rows = composition[composition["axes_removed"] == composition["axes_removed"].max()]
    hardest_rows = hardest_rows[hardest_rows["specificity"] > 0]
    composition_limitation = (
        f"* Differential expression between bulk {POS} and adjacent {NEG} tissue reflects cell "
        f"composition as well as cell state, and a marker score alone classifies well here. "
        f"Removing every marker axis from every {FEAT} and refitting still leaves AUC "
        f"{hardest_rows['auc'].min():.3f} to {hardest_rows['auc'].max():.3f} for "
        f"{len(hardest_rows)} of the {len(models)} models, so the separation is **not reducible "
        f"to these axes**. It is not a purity correction: the adjustment is linear, the markers "
        f"are a crude proxy, and composition that is not linear in them stays in the data. Two "
        f"penalized fits degenerate to the majority rule under the adjustment, which is a "
        f"fitting outcome and is reported as such. The enrichment is not adjusted at all.")
else:
    composition_limitation = (
        f"* Differential expression between bulk {POS} and adjacent {NEG} tissue reflects cell "
        f"composition as well as cell state. Nothing here adjusts for composition.")
r.h2("Limitations")
r.md(f"""
{split_limitation}
* The test set has few {NEG} samples. Specificity and NPV depend on few cases. Where a model
  makes no error on them, the bootstrap interval collapses to zero width: that is a property
  of resampling an error-free vector, not evidence of certainty.
* This test set cannot distinguish the models. See the Summary for the arithmetic.
* **The heatmap, the clustering and the enrichment all use a {FEAT} ranking computed with the
  class labels on the full cohort.** They are descriptive and they are not independent of the
  labels.
{confounding_limitation}
* **Every {NEG} sample is tissue adjacent to a tumour**, not tissue from a person without
  cancer. Nothing here supports a diagnostic or screening interpretation.
{composition_limitation}
* The enrichment universe includes {FEAT}s that are undetected across the cohort, and the
  result is sensitive to that choice.
* The pairwise tests treat every sample as independent. A few {GROUP}s contribute more than
  one sample, which this does not account for. It changes no conclusion above.
""" + ("* Normals differ between data types. The copy-number normals are a different tissue from the\n"
       "  expression normals; see the sample-type codes in that section.\n"
       if enabled("copy_number") else ""))

# ---- Appendix --------------------------------------------------------------------------------------
outputs = [
    ("data/samples.csv", "Sample table with sample_id, group, class and extra columns"),
    ("data/features.csv", f"{FEAT.capitalize()} table with feature_id, symbol and entrez"),
    ("data/train_test_split.csv", "Train/test assignment of every sample"),
    ("results/feature_selection/top_genes_full_cohort.tsv", f"Top {FEAT}s on the full cohort"),
    ("results/classification/bss_wss_ranking_train.tsv", f"{FEAT.capitalize()} ranking on the training set"),
    ("results/classification/<model>_{predictions,metrics,confusion_matrix}.tsv", "Per-model test-set outputs"),
    ("results/classification/<model>_genes.tsv", f"Per-{FEAT} weights, for methods that have them"),
    ("results/classification/model_comparison.tsv", "Metrics of every model, with Wilson intervals"),
    ("results/classification/bootstrap_ci.tsv", f"{GROUP.capitalize()} bootstrap intervals of every metric"),
    ("results/classification/pairwise_tests.tsv", "McNemar and DeLong tests for every pair of models"),
    ("results/classification/misclassified_samples.tsv", "Test samples misclassified by at least one model"),
    ("results/baselines/baselines.tsv", "Descriptive baselines on the same test samples"),
    ("results/baselines/single_feature_scan.tsv", f"How many single {FEAT}s reach each balanced accuracy"),
    ("results/baselines/top_single_features.tsv", f"The 50 best single {FEAT}s, each with one threshold"),
    *([("results/clustering/<method>_{assignments,contingency}.tsv", "Per-method clustering outputs")]
      if enabled("clustering") else []),
    *([("results/enrichment/reactome.tsv", "Reactome enrichment"),
       ("results/enrichment/reactome_{sensitivity,variants}.tsv",
        "Pathway counts and pathways under each universe and direction")]
      if enabled("enrichment") else []),
    *([("results/copy_number/per_sample.tsv", "Per-sample copy-number summary")] if enabled("copy_number") else []),
    *([("results/design/covariate_confounding.tsv", "Each processing covariate used alone as a classifier"),
       ("results/design/mixed_level_models.tsv", "Every model on the samples where the covariate cannot help")]
      if enabled("design") else []),
    *([("results/repeated_splits/per_split.tsv", f"Every model on every repeated {GROUP}-level split"),
       ("results/repeated_splits/summary.tsv", "Spread of each model over the repeated splits")]
      if enabled("repeated_splits") else []),
    *([("results/composition/performance.tsv", "Every model under every composition adjustment"),
       ("results/composition/axis_summary.tsv", "What each composition axis is, before any model")]
      if enabled("composition") else []),
    ("data/models/<model>.rds", "Fitted model objects, not versioned"),
]
r.appendix(outputs, env_files=list(inp.envs), config_files=list(inp.config), session_file=inp.session)
r.write(out.html)
