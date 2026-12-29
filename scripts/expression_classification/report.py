"""Render the project report from the released tables and figures."""

import argparse
import hashlib
import importlib.util
import json
import os
import platform
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import yaml

MODEL_NAMES = {
    "logistic": "Logistic regression",
    "mlp": "MLP",
    "svm": "SVM",
    "forest": "Random forest",
    "pca": "PCA + logistic",
    "autoencoder": "Autoencoder + logistic",
}


def one(rows: pd.DataFrame) -> pd.Series:
    if len(rows) != 1:
        raise ValueError(f"Expected one row, found {len(rows)}")
    return rows.iloc[0]


def comparison_table(report, rows: pd.DataFrame, caption: str) -> None:
    shown = rows.assign(
        model=rows["model"].map(MODEL_NAMES),
        accuracy_ci=rows.apply(
            lambda row: f"[{row['accuracy_ci_lower']:.3f}, {row['accuracy_ci_upper']:.3f}]", axis=1
        ),
    )[["model", "macro_f1", "accuracy", "accuracy_ci", "errors", "test_samples"]]
    report.table(
        shown.rename(
            columns={
                "model": "Model",
                "macro_f1": "Macro F1",
                "accuracy": "Accuracy",
                "accuracy_ci": "95% Wilson interval",
                "errors": "Errors",
                "test_samples": "Test samples",
            }
        ),
        caption + " The error count is the number of misclassified test samples, which is "
        "what separates these models; the Wilson interval is what that many samples support.",
    )


def aim_and_data(report, tables: dict[str, pd.DataFrame]) -> None:
    splits = tables["split_summary"]
    totals = splits.query("`class` == 'all_classes'").set_index("partition")["samples"]
    report.h2("Aim, data and splits")
    report.md(f"""
        Five tumour types are classified from bulk RNA-seq expression.
        The question is whether a neural network beats regularized logistic regression.
        Macro F1 is the primary metric, so every class carries equal weight.
        All samples are tumours, so this is not a screening or diagnostic study.

        The UCI gene expression cancer RNA-Seq dataset supplies 801 samples and 20,531 features.
        Sample identifiers were verified unique and aligned between matrix and labels.
        No duplicate expression profile was found.
        Splits are stratified by class with seed 42:
        {int(totals['train'])} training, {int(totals['validation'])} validation
        and {int(totals['test'])} test samples.
        The frozen sample identifiers live in `data/split_manifest.json`.
    """)
    report.table(
        splits.query("`class` != 'all_classes'").pivot(
            index="class", columns="partition", values="samples"
        )[["train", "validation", "test"]].reset_index().rename(columns={"class": "Class"}),
        "Samples per class and partition. The proportions are 70, 15 and 15 percent.",
    )
    report.md("""
        The 1,000 highest-variance features were selected on the training partition alone.
        `StandardScaler` was fitted on the same partition and applied unchanged elsewhere.
        Every training rule verifies the SHA-256 of the manifest and of the preprocessing bundle.
    """)


def initial_comparison(report, tables: dict[str, pd.DataFrame]) -> None:
    comparison = tables["model_comparison"]
    contrast = one(tables["primary_contrast"])
    logistic = one(comparison.query("model == 'logistic'"))
    mlp = one(comparison.query("model == 'mlp'"))
    report.h2("Confirmatory comparison: MLP against logistic regression")
    report.kpis(
        [
            (f"{mlp['macro_f1']:.3f}", "MLP macro F1"),
            (f"{logistic['macro_f1']:.3f}", "Logistic macro F1"),
            (f"{contrast['point_difference']:+.3f}", "Difference in macro F1"),
            (
                f"[{contrast['ci_lower']:.3f}, {contrast['ci_upper']:.3f}]",
                "95% bootstrap interval",
            ),
        ]
    )
    candidates = tables["validation_candidates"].query("stage == 'initial'")
    saturated = candidates.query("validation_macro_f1 == 1.0")
    chosen = {
        row["model"]: json.loads(row["configuration"])
        for _, row in candidates.query("selected").iterrows()
    }
    errors = {
        name: int(round(row["test_samples"] * (1 - row["accuracy"])))
        for name, row in (("MLP", mlp), ("logistic regression", logistic))
    }
    n_test = int(mlp["test_samples"])
    # Smallest two-sided exact binomial p any discordance can give, if every error of the
    # weaker model were a sample the stronger one gets right.
    floor_p = 2 * 0.5 ** max(errors.values()) if max(errors.values()) else 1.0
    report.md(f"""
        Both models used the same transformed features and the same frozen partitions.
        Candidate selection used validation macro F1 only; test labels stayed closed until both
        models were frozen. {len(saturated)} of the {len(candidates)} candidates of these two
        models reached validation macro F1 1.000, so the tie-breaking rules of the protocol
        decided: `C` = {chosen['logistic']['C']} for logistic regression and learning rate
        {chosen['mlp']['learning_rate']} for the MLP.

        On the {n_test} test samples the MLP missed {errors['MLP']} and logistic regression
        missed {errors['logistic regression']}. The paired class-stratified bootstrap with
        {int(contrast['n_resamples']):,} replicates gives
        {contrast['point_difference']:+.4f} macro F1 for the MLP, interval
        [{contrast['ci_lower']:.4f}, {contrast['ci_upper']:.4f}].
        The lower bound touches zero, so the advantage is not established.
        The interval is conditional on these fitted models and is not an equivalence claim.

        **This comparison could not have succeeded.** With logistic regression missing
        {errors['logistic regression']} of {n_test} samples, even a model that classified every
        test sample correctly would differ from it on only {errors['logistic regression']}, and
        an exact paired test on {errors['logistic regression']} discordant samples cannot give a
        two-sided p below {floor_p:.2f}. The project question has no answer on this test set.
        The honest statement is **cannot be determined here**, not that one model is slightly
        better. Separating these models needs more test samples or repeated resampling, not a
        different model.
    """)
    comparison_table(
        report,
        comparison.query("stage == 'initial'"),
        "Confirmatory test results. Selection never used these numbers.",
    )
    report.figure("plots/logistic_confusion.png", "Logistic regression on the test partition.")
    report.figure("plots/mlp_confusion.png", "MLP on the test partition.",
                  code=["logistic_confusion"])
    report.figure(
        "plots/mlp_training_history.png",
        "Training and validation loss of the selected MLP. Early stopping restored the best "
        "epoch. The loss axis is logarithmic because the two curves span four orders of "
        "magnitude, and on a linear axis the first epoch set the scale and flattened the rest.",
    )


def exploratory(report, tables: dict[str, pd.DataFrame]) -> None:
    comparison = tables["model_comparison"]
    report.h2("Exploratory models")
    report.md("""
        The test partition had already been opened for the confirmatory comparison.
        Everything in this section is therefore descriptive. It cannot confirm anything,
        and no candidate was changed after these numbers were seen.
    """)
    report.h3("SVM and random forest")
    report.md("""
        Both reuse the frozen partitions, the same 1,000 features and the same class encoding.
        The SVM selected a linear kernel with `C` = 0.01; four linear candidates tied at
        validation macro F1 1.000 and the first listed one was taken.
        The forest selected depth 20 with five samples per leaf, again a tie among six candidates.
    """)
    comparison_table(
        report, comparison.query("stage == 'extension'"), "Exploratory test results."
    )
    report.figure("plots/svm_confusion.png", "SVM on the test partition.",
                  code=["logistic_confusion"])
    report.figure("plots/forest_confusion.png", "Random forest on the test partition.",
                  code=["logistic_confusion"])

    report.h3("Dimensionality reduction")
    report.md("""
        PCA and an autoencoder both reduce the 1,000 standardized features to 50, fitted on the
        training partition alone. A `StandardScaler` on the reduced training features prevents an
        unfair regularization comparison. A logistic classifier follows either reduction.
        The autoencoder reserved 10 percent of training samples for reconstruction validation
        and never used the outer validation partition for early stopping.
    """)
    reduction = comparison.query("stage == 'reduction'")
    red_errors = (reduction["test_samples"] * (1 - reduction["accuracy"])).round().astype(int)
    report.md(f"""
        The two reductions differ by {int(red_errors.max() - red_errors.min())} test
        {"sample" if int(red_errors.max() - red_errors.min()) == 1 else "samples"}
        out of {int(reduction['test_samples'].iloc[0])}, which is not a difference either
        reduction can be said to own. Until 2026-12-28 the autoencoder value also moved between
        runs, from macro F1 0.9728 to 0.9861 and back, a swing as wide as the whole gap to PCA.
        That instability has been removed rather than described: the fit now pins TensorFlow to
        one thread in each pool and repeats bit for bit, as the Limits section records.
    """)
    comparison_table(
        report, reduction,
        "Exploratory test results after reduction. The autoencoder fit is pinned to one "
        "thread and reproduces exactly; before 2026-12-28 it did not. See Limits.",
    )
    report.figure("plots/pca_confusion.png", "PCA followed by logistic regression.",
                  code=["logistic_confusion"])
    report.figure("plots/autoencoder_confusion.png", "Autoencoder followed by logistic regression.",
                  code=["logistic_confusion"])
    report.figure(
        "plots/pca_scree.png",
        "Explained variance of the 50 principal components fitted on the training partition.",
    )
    report.figure(
        "plots/pca_component_loadings.png",
        "Features with the largest absolute loading on the first two components. "
        "Loadings explain the projection, not biology.",
    )


def across_models(report, tables: dict[str, pd.DataFrame]) -> None:
    comparison = tables["model_comparison"]
    per_class = tables["per_class_metrics"]
    report.h2("All six models side by side")
    best = comparison.sort_values("macro_f1", ascending=False).iloc[0]
    n_test = int(comparison["test_samples"].iloc[0])
    counts = (comparison["test_samples"] * (1 - comparison["accuracy"])).round().astype(int)
    report.md(f"""
        Every model exceeds macro F1 {comparison['macro_f1'].min():.2f} on the test partition.
        The whole spread between the first and the last of them is
        {counts.max() - counts.min()} test {"sample" if counts.max() - counts.min() == 1 else "samples"}:
        the models make between {counts.min()} and {counts.max()} errors out of {n_test}.
        {MODEL_NAMES[best['model']]} has the highest macro F1, {best['macro_f1']:.3f}, and that
        is not a finding about the method. **No ranking below should be read as one model
        being better than another.** Differences this size cannot be distinguished on
        {n_test} samples; see the confirmatory section for the arithmetic.
        Mixing confirmatory and exploratory models in one chart is a presentation convenience.
        The first two rows were frozen before the test labels were opened; the other four were
        not. The autoencoder row was a single draw of an unstable fit until 2026-12-28 and is
        now reproducible.
    """)
    comparison_table(
        report, comparison,
        f"Test macro F1 and accuracy of every model, on {n_test} samples. "
        "Rows below the first two are exploratory, fitted after the test labels were opened. "
        "The autoencoder fit is pinned to one thread and reproduces exactly.",
    )
    report.figure(
        "plots/model_comparison.png",
        "Macro F1 and accuracy across all six models. The first two are confirmatory; the "
        "other four are exploratory. "
        "The bars span a range of one or two misclassified samples. The axis uses the short "
        "model keys: `pca` and `autoencoder` are the reduction plus logistic regression "
        "pipelines named in full in the tables, not classifiers of their own.",
    )
    report.md("""
        Per-class metrics show where the errors sit. COAD has the fewest test samples,
        so a single error moves its recall by eight percentage points.
    """)
    report.table(
        per_class.assign(model=per_class["model"].map(MODEL_NAMES))[
            ["model", "class", "precision", "recall", "f1", "support"]
        ].rename(
            columns={
                "model": "Model",
                "class": "Class",
                "precision": "Precision",
                "recall": "Recall",
                "f1": "F1",
                "support": "Samples",
            }
        ),
        "Per-class precision, recall and F1 on the test partition.",
        collapsed=True,
    )
    mixed = ("Confirmatory models (logistic regression, MLP) and exploratory ones are drawn "
             "alike. The axis uses the short "
             "model keys: `pca` and `autoencoder` are the reduction plus logistic regression "
             "pipelines named in full in the tables, not classifiers of their own.")
    report.figure("plots/per_class_precision.png", f"Precision by class and model. {mixed}",
                  code=["per_class_f1"])
    report.figure("plots/per_class_recall.png", f"Recall by class and model. {mixed}",
                  code=["per_class_f1"])
    report.figure("plots/per_class_f1.png", f"F1 by class and model. {mixed}")
    curve_note = ("Every curve lies on the frame and on the others, so only the last one drawn "
                  "is visible. Read the per-class values from the legend, not from the lines.")
    report.figure("plots/roc_curves.png", f"One-vs-rest ROC curves with AUC per class. {curve_note}")
    report.figure(
        "plots/precision_recall_curves.png",
        f"Precision-recall curves with average precision per class. {curve_note}",
    )
    report.md("""
        An AUC of 1.000 in the legend is rounded and can coexist with a misclassified sample,
        because the ranking of one class against the rest can be perfect while the arg-max is not.
        The rounding also hides every difference between the models in these two figures.
    """)
    report.figure(
        "plots/calibration.png",
        "Reliability diagrams per class, 10 uniform bins over 121 test samples. Marker area is "
        "the number of samples in the bin and the points are deliberately not joined: most "
        "bins hold one or two samples, and lines across them drew structure the data cannot "
        "support. A small marker far from the diagonal is one sample, not miscalibration.",
    )
    for name in ("BRCA", "COAD", "KIRC", "LUAD", "PRAD"):
        report.figure(
            f"plots/probability_histogram_{name}.png",
            f"Predicted probability of {name}, one panel per model, 20 bins, logarithmic "
            f"count axis. The six models used to be drawn filled on one pair of axes, where "
            f"each covered the ones before it and logistic regression was invisible.",
            code=["probability_histogram_BRCA"],
        )
    report.figure(
        "plots/top_features_variance.png",
        "Genes with the highest training-set variance. Variance is a selection filter, "
        "not evidence of biological importance. The axis is the variance of the values as "
        "distributed in the source file; the scale of those values is undocumented, so the "
        "magnitudes have no unit and only their order matters.",
    )


def baselines(report, tables: dict[str, pd.DataFrame]) -> None:
    table = tables["baseline_comparison"].set_index("baseline")
    comparison = tables["model_comparison"]
    worst = comparison.loc[comparison["errors"].idxmax()]
    centroid, majority = table.loc["centroid_all"], table.loc["majority"]
    gene, ten = table.loc["one_gene"], table.loc["logistic_variance"]
    tied = comparison.query("errors == @centroid.errors")
    report.h2("How hard is the task: descriptive baselines")
    report.md(f"""
        The released comparison never measured the floor, so "the task is easy" was asserted
        rather than shown. These four baselines measure it. **Every one of them is descriptive.**
        They were added on 2026-12-28 after the repository audit, they were scored on the same
        frozen partitions after the test labels had been opened, and none of them competed for
        selection or could change any released model. They are not preprocessed through the
        frozen bundle: they read the raw matrix directly.

        Predicting the majority class gives macro F1 {majority.macro_f1:.3f}, which is the floor.
        A **nearest centroid on all {int(centroid.features):,} raw features**, with nothing
        fitted but the five class means, makes {int(centroid.errors)} errors of
        {int(centroid.test_samples)} and reaches macro F1 {centroid.macro_f1:.3f}. That matches
        {len(tied)} of the six released pipelines
        ({", ".join(MODEL_NAMES[name] for name in tied["model"])}) and beats
        {MODEL_NAMES[worst['model']]}, which makes {int(worst.errors)}.
        Logistic regression on only the {int(ten.features)} highest-variance genes reaches
        {ten.macro_f1:.3f}, and a single gene with four thresholds reaches {gene.macro_f1:.3f}.

        The reading is that almost all of the separation is available without any of the
        modelling this project performed, and that the remaining headroom between the floor
        and a tuned pipeline is one or two samples wide. This does not make the released
        results wrong; it makes the comparison between them uninformative.
    """)
    report.table(
        table.reset_index().assign(baseline=lambda frame: frame["baseline"].str.replace("_", " "))[
            ["baseline", "description", "features", "macro_f1", "accuracy", "errors", "test_samples"]
        ].rename(
            columns={
                "baseline": "Baseline",
                "description": "Definition",
                "features": "Features",
                "macro_f1": "Macro F1",
                "accuracy": "Accuracy",
                "errors": "Errors",
                "test_samples": "Test samples",
            }
        ),
        "Descriptive baselines on the frozen test partition, trained on the frozen training "
        "partition. Source: `results/baseline_comparison.tsv`, rule `baselines`. The one-gene "
        "and ten-gene selections use training labels only, which is the most generous reading "
        "of a baseline.",
    )


def stability(report, tables: dict[str, pd.DataFrame]) -> None:
    """Seeds, partitions and smaller regimes. Every number below is read from the tables."""
    seeds = tables["seed_stability"]
    partitions = tables["partition_stability"]
    curve = tables["learning_curve"]
    test_n = int(seeds["test_samples"].iloc[0])
    mlp_seeds = seeds.query("model == 'mlp'")
    auto_seeds = seeds.query("model == 'autoencoder'")
    released_seed = int(seeds.loc[seeds["released"], "seed"].iloc[0])
    released_rows = seeds[seeds["released"]].set_index("model")

    counts = partitions.pivot(index="seed", columns="model", values="errors")
    spread = partitions.groupby("model")["errors"].agg(["min", "median", "max"])
    paired = (counts["mlp"] - counts["logistic"]) if {"mlp", "logistic"} <= set(counts) else None
    sizes = curve.query("axis == 'training_fraction'")
    genes = curve.query("axis == 'n_genes'")
    smallest = sizes.loc[sizes["train_samples"].idxmin()]
    fewest = genes.loc[genes["n_features"].idxmin()]

    report.h2("How stable is any of this: seeds, partitions and smaller regimes")
    report.md(f"""
        The released numbers come from one partition, and the two TensorFlow pipelines from one
        training seed. Nothing in the released report says how much either choice is worth.
        These three analyses say it. **All of them are descriptive**, added on 2026-12-29 after
        the repository audit: the frozen partition and the frozen preprocessing bundle are read
        and never replaced, every hyperparameter is the one the released validation records
        name, and nothing here selected anything.

        **The training seed.** Refitted under {len(mlp_seeds)} seeds on the frozen partitions,
        the MLP makes {int(mlp_seeds['errors'].min())} to {int(mlp_seeds['errors'].max())}
        errors of {test_n} and the autoencoder pipeline
        {int(auto_seeds['errors'].min())} to {int(auto_seeds['errors'].max())}. Seed
        {released_seed} is the released run: it returns macro F1
        {released_rows.loc['mlp', 'macro_f1']:.4f} for the MLP and
        {released_rows.loc['autoencoder', 'macro_f1']:.4f} for the autoencoder, the published
        values to four decimals, which is the check that this analysis runs the same pipeline.
        {_released_position(seeds)} The autoencoder's
        reducer stops anywhere between epoch
        {min(int(text.split()[-1]) for text in auto_seeds['detail'])} and
        {max(int(text.split()[-1]) for text in auto_seeds['detail'])} depending on the seed
        alone. **A one-sample advantage therefore cannot be attributed to an architecture**:
        the seed moves the result by as much or more.

        **The partition.** Repeated on {partitions['partition'].nunique()} fresh stratified
        partitions, with preprocessing refitted inside each one, the models make
        {int(spread['min'].min())} to {int(spread['max'].max())} errors of
        {int(partitions['test_samples'].median())}.
        {_paired_sentence(paired)}

        **Smaller regimes.** With {int(smallest['train_samples'])} training samples instead of
        {int(sizes['train_samples'].max())}, the models still reach macro F1
        {sizes[sizes['train_samples'] == smallest['train_samples']]['macro_f1'].min():.3f} to
        {sizes[sizes['train_samples'] == smallest['train_samples']]['macro_f1'].max():.3f}. Only
        when the selector is cut to {int(fewest['n_features'])} genes do the pipelines separate
        at all, and even there the span is
        {genes[genes['n_features'] == fewest['n_features']]['macro_f1'].min():.3f} to
        {genes[genes['n_features'] == fewest['n_features']]['macro_f1'].max():.3f}. This is the
        regime the audit expected: with five organs and a thousand genes, the task saturates
        long before the method matters. {_monotone_sentence(sizes)}
    """)
    report.figure(
        "plots/seed_stability.png",
        f"Test errors of the two TensorFlow pipelines under {len(mlp_seeds)} training seeds, "
        f"with the partitions, the preprocessing and every hyperparameter held fixed. "
        f"Source: `results/seed_stability.tsv`.",
    )
    report.figure(
        "plots/partition_stability.png",
        f"Test errors on {partitions['partition'].nunique()} fresh stratified partitions. Each "
        "point is a whole pipeline refitted on that partition, preprocessing included. The "
        "frozen partition is not among them and keeps every released number. Source: "
        "`results/partition_stability.tsv`.",
    )
    report.figure(
        "plots/learning_curve.png",
        "Test macro F1 against training-set size and against the number of genes kept. Both "
        "axes are logarithmic. The validation partition keeps its frozen membership, because "
        "here it only provides early stopping. Source: `results/learning_curve.tsv`.",
    )
    report.table(
        spread.reset_index().rename(
            columns={"model": "Model", "min": "Fewest errors", "median": "Median",
                     "max": "Most errors"}
        ),
        f"Errors over {partitions['partition'].nunique()} partitions, by model. "
        "Source: `results/partition_stability.tsv`.",
    )
    report.table(
        seeds.rename(
            columns={"model": "Pipeline", "seed": "Seed", "released": "Released run",
                     "detail": "Detail",
                     "macro_f1": "Macro F1", "accuracy": "Accuracy", "errors": "Errors",
                     "test_samples": "Test samples"}
        ),
        "Every seed, with the epoch each fit stopped at. Source: `results/seed_stability.tsv`.",
        collapsed=True,
    )
    report.table(
        curve.rename(
            columns={"axis": "Axis", "value": "Value", "model": "Model",
                     "train_samples": "Training samples", "n_features": "Genes",
                     "macro_f1": "Macro F1", "accuracy": "Accuracy", "errors": "Errors",
                     "test_samples": "Test samples"}
        ),
        "Every regime of the learning curve. Source: `results/learning_curve.tsv`.",
        collapsed=True,
    )


def _released_position(seeds: pd.DataFrame) -> str:
    """Where the released seed falls inside the range its own pipeline spans."""
    worst = [
        MODEL_NAMES.get(name, name)
        for name, rows in seeds.groupby("model")
        if rows.loc[rows["released"], "errors"].iloc[0] == rows["errors"].max()
        and rows["errors"].min() < rows["errors"].max()
    ]
    if not worst:
        return ""
    return (
        f"The released run is the worst seed of the set for {', '.join(sorted(worst))}, which "
        f"is luck of the draw in the unfavourable direction and not a flaw: no seed was chosen."
    )


def _monotone_sentence(sizes: pd.DataFrame) -> str:
    """Name the models that do not peak at the full training set, if there are any."""
    largest = int(sizes["train_samples"].max())
    smaller = sizes[sizes["train_samples"] < largest]
    full = sizes[sizes["train_samples"] == largest].set_index("model")["macro_f1"]
    # Strictly higher, not merely tied: a tie means the curve is flat, which is the ordinary
    # reading of a saturated task and not evidence of noise.
    beats = smaller[smaller["macro_f1"] > smaller["model"].map(full)]
    if beats.empty:
        return "No model scores higher on a smaller training set than on the full one."
    peaks = beats.loc[beats.groupby("model")["macro_f1"].idxmax()]
    names = ", ".join(
        f"{MODEL_NAMES.get(row.model, row.model)} on {int(row.train_samples)}"
        for row in peaks.itertuples()
    )
    return (
        f"Nor is any of it monotone. These score higher on a smaller training set than on all "
        f"{largest} samples: {names}. A curve that falls when data is added is measuring noise "
        f"of the same size as every difference the released comparison reports."
    )


def _paired_sentence(paired) -> str:
    """The MLP minus logistic error difference over the repeated partitions, in words."""
    if paired is None:
        return ""
    better = int((paired < 0).sum())
    equal = int((paired == 0).sum())
    worse = int((paired > 0).sum())
    return (
        f"The confirmatory contrast, which the frozen partition could not resolve, now has a "
        f"distribution: the MLP makes fewer errors than logistic regression on **{better}** of "
        f"those partitions, the same number on **{equal}** and more on **{worse}**, a mean "
        f"difference of {paired.mean():+.2f} samples. That is the sampling variation the "
        f"released single-partition comparison never had."
    )


def limits(report, tables: dict[str, pd.DataFrame]) -> None:
    candidates = tables["validation_candidates"]
    ties = candidates.query("validation_macro_f1 == 1.0")
    report.h2("Limits")
    report.md(f"""
        **Validation saturated.** {len(ties)} of {len(candidates)} candidates reached
        validation macro F1 1.000. Selection could not discriminate, so the tie-breaking rules
        of the protocols decided every hyperparameter. Published hyperparameters from this
        project carry no evidence of being better than their alternatives.

        **The task is easy, and this is now measured.** Five tumour types of different organs
        differ strongly in expression. A nearest centroid on the raw features, with nothing
        fitted but the class means, ties most of the released pipelines; see the baseline
        section. Near-perfect accuracy is expected and says little about harder questions.

        **One cohort only.** All samples come from the same source release. Patient-level or
        batch-level dependence between samples was not excluded, and no external cohort was used.
        Nothing here validates a biomarker or a clinical method.

        **Batch or site may be confounded with tumour type, and it cannot be tested here.**
        The five tumour types were collected and processed by different centres, so a model
        could separate them on technical signal rather than on expression biology. The dataset
        carries no batch, plate or site column, and a random split cannot separate a technical
        effect from a biological one: both are present in training and test alike. This is a
        different problem from dependence between samples, and neither is excluded.

        **No model difference is established.** The models differ by one or two test samples
        out of 121. The confirmatory comparison could not have reached significance at this
        sample size, so its answer is "cannot be determined here".

        **Exploratory models.** SVM, forest, PCA and the autoencoder were fitted after the test
        labels had been opened. They are descriptive only.

        **The autoencoder used to move between runs, and no longer does.** Three runs on
        2026-12-28 stopped at epochs 36, 34 and 31 and gave test macro F1 0.9728, 0.9861 and
        0.9728, always the same COAD sample predicted as LUAD. The cause was the size of the
        TensorFlow thread pools: a different pool size changes the order in which partial sums
        are added, floating-point addition is not associative, and the fit diverges from there.
        Both pools are now pinned to one thread, op determinism is enabled, and the thread count
        travels in every run record. Retrained under 8 CPUs and again under 2, the fit returns
        the same epoch, the same reconstruction losses to the last digit and a bit-identical
        reduced-space scaler. The published value is what those runs give. The guarantee covers
        the thread count, not the TensorFlow build, and a saved `.keras` archive stores
        modification times, so its digest changes on every rewrite while its contents do not.

        **Reproducible is not the same as stable.** Pinning the threads makes the same seed
        give the same fit; it does not make the fit independent of the seed. The seed section
        above refits both TensorFlow pipelines under several seeds and the autoencoder moves
        between them. The released value is one draw of a reproducible procedure, not a
        property of the architecture.
    """)
    report.table(
        candidates.query("stage == 'initial'")[
            ["model", "position", "configuration", "validation_macro_f1", "selected"]
        ].rename(
            columns={
                "model": "Model",
                "position": "Order",
                "configuration": "Configuration",
                "validation_macro_f1": "Validation macro F1",
                "selected": "Selected",
            }
        ),
        "Every confirmatory candidate and its validation score.",
        collapsed=True,
    )


def reproducibility(report) -> None:
    report.h2("How to reproduce it")
    report.md("""
        The raw matrix stays outside the repository, under `$DATA/multiclass_cancer_classification/`,
        and `data/raw_checksums.sha256` records its digests. The pipeline reads the path from the
        environment.

        ```bash
        conda activate genomic-variants     # Snakemake 9
        cd multiclass_cancer_classification
        export DATA=/path/to/datasets
        snakemake -n --use-conda            # dry-run
        snakemake --use-conda --cores 2
        ```

        Each rule writes to `logs/`. The split and preprocessing rules compare their output against
        the digests in `config.yaml` and stop the run when either changes.
    """)


def appendix(report, project: Path, manifest: dict, hashes: pd.DataFrame, session: str) -> None:
    outputs = [
        ("results/model_comparison.tsv", "Test macro F1 and accuracy of every model"),
        ("results/per_class_metrics.tsv", "Per-class precision, recall, F1 and sample counts"),
        ("results/confusion_matrices.tsv", "Confusion matrices in long form"),
        ("results/validation_candidates.tsv", "Every candidate and its validation macro F1"),
        ("results/primary_contrast.tsv", "Paired bootstrap contrast of MLP minus logistic"),
        ("results/split_summary.tsv", "Samples per class and partition"),
        ("reports/*_validation.json", "Selection records with model digests"),
        ("reports/*_test_metrics.json", "Released test metrics with input digests"),
        ("data/split_manifest.json", "Frozen train, validation and test sample identifiers"),
        ("plots/", "Every figure of this report"),
    ]
    report.appendix(
        outputs,
        env_files=[path for path in manifest["environments"] if path.endswith(".yaml")],
        config_files=list(manifest["configuration"]),
        session_file="reports/session_info.txt",
    )
    report.h3("Input digests")
    report.table(hashes, "SHA-256 of every file this report read.", collapsed=True)
    report.h3("Documents")
    rows = "\n".join(
        f"| [`{path}`]({path.replace('reports/', '')}) | protocol, training or review record |"
        for path in manifest["documentation"]
        if path.startswith("reports/")
    )
    report.md(f"| Document | Contents |\n|---|---|\n{rows}")
    report.code(session, collapsed=True, summary="Show the renderer session")


def render(report, project: Path, manifest: dict, tables, hashes, session) -> None:
    aim_and_data(report, tables)
    initial_comparison(report, tables)
    exploratory(report, tables)
    across_models(report, tables)
    baselines(report, tables)
    stability(report, tables)
    limits(report, tables)
    reproducibility(report)
    appendix(report, project, manifest, hashes, session)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the multiclass tumour report.")
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports"),
        help="Absolute path or path relative to the project (default: reports).",
    )
    args = parser.parse_args()
    project = args.project.resolve()
    # Figures, tables and the appendix are addressed relative to the project, as in config/report.yaml.
    os.chdir(project)
    output = project / args.output_dir
    config = yaml.safe_load((project / "config/report.yaml").read_text(encoding="utf-8"))
    manifest = config["inputs"]

    rows = []
    for role, paths in manifest.items():
        for path in paths:
            with (project / path).open("rb") as file:
                digest = hashlib.file_digest(file, "sha256").hexdigest()
            rows.append({"role": role, "path": path, "sha256": digest})
    hashes = pd.DataFrame(rows)

    helper = next(path for path in manifest["renderer"] if Path(path).name == "html_report.py")
    spec = importlib.util.spec_from_file_location("html_report", project / helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.Report(
        "Multiclass tumour classification from RNA-seq",
        subtitle="Neural network against regularized logistic regression on five tumour types",
        date=config["date"],
        code_files=[project / path for path in manifest["figure_code"]],
    )
    tables = {
        Path(path).stem: pd.read_csv(project / path, sep="\t") for path in manifest["tables"]
    }
    session = "\n".join(
        [
            f"Python: {platform.python_implementation()} {platform.python_version()}",
            f"Platform: {platform.system()} {platform.machine()}",
            *(f"{package}: {version(package)}" for package in ("pandas", "Markdown", "PyYAML")),
        ]
    ) + "\n"
    output.mkdir(parents=True, exist_ok=True)
    (output / "session_info.txt").write_text(session, encoding="utf-8")
    render(report, project, manifest, tables, hashes, session)
    report.write(output / "report.html")
    hashes.to_csv(output / "report_inputs.tsv", sep="\t", index=False)
    print(f"{(output / 'report.html').relative_to(project)}: {len(hashes)} inputs")


if __name__ == "__main__":
    main()
