import argparse
import hashlib
import importlib.util
import platform
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import yaml


MODEL_NAMES = {
    "prior": "Training-fold prevalence",
    "logistic": "Logistic",
    "balanced": "Class-weighted logistic",
    "svm": "RBF SVM",
    "extra": "Extra Trees",
    "rf": "Random Forest",
    "xgb": "XGBoost",
}


def one(rows):
    if len(rows) != 1:
        raise ValueError(f"Expected one aggregate row, found {len(rows)}")
    return rows.iloc[0]


def metrics_table(report, rows, columns, caption, **kwargs):
    shown = rows.assign(model=rows["model"].map(MODEL_NAMES))[list(columns)]
    report.table(shown.rename(columns=columns), caption, **kwargs)


def cohort_sections(report, tables):
    retention = tables["retention"].query(
        "analysis == 'retention' and cohort_role == 'primary' and "
        "source_group == 'all_groups' and query_type == 'all_routes'"
    )
    classes = retention.query("published_class != 'all_classes'")
    totals = one(retention.query("published_class == 'all_classes'"))
    positive = one(classes.query("published_class == 'BBB+'"))
    structures = tables["structure_qc"]
    source = one(structures.query("metric == 'source_records_reconciled'"))
    cohorts = structures.query(
        "metric == 'view_membership' and unit == 'distinct_structure' and published_class.isna()"
    ).set_index("view")["count"]

    report.h2("Aim, data and linkage bias")
    report.md(f"""
        Predict the published B3DB BBB+/BBB− label from small-molecule structure.
        The project also develops a reproducible MLflow workflow.
        Future mechanism models would require separate, adequate experimental evidence.

        The pinned B3DB base classification file contained {source['count']:,} records.
        Later additions were excluded. Groups A and B supplied benchmark labels.
        PubChem cross-checked identity using CIDs and structure identifiers.
        This does not validate the underlying experimental label.
        Unmatched, ambiguous or discordant records were quarantined.
        Group D was reserved for conflict audit.
    """)
    report.table(
        classes[["published_class", "denominator", "matched"]].assign(
            Retained=classes["retention_rate"].map("{:.2%}".format)
        ).rename(columns={"published_class": "Published class", "denominator": "Records",
                          "matched": "Matched"}),
        "Initial A+B identity linkage, before downstream exclusions.",
    )
    report.md(f"""
        BBB+ prevalence rose from {positive.denominator / totals.denominator:.1%}
        before linkage to {positive.matched / totals.matched:.1%} after linkage.
        Missing identifier matches explained more differential retention than incomplete stereo.
        Class weighting cannot recover the missing chemistry.

        The strict cohort contains {cohorts.strict_primary:,} structures.
        The expanded cohort contains {cohorts.expanded_primary:,}, including all strict structures.
        Its additions have concordant graphs with incomplete stereochemistry.
        Neither cohort imputes a stereoisomer. A name–structure conflict was excluded from both.
        The {cohorts.matched_transfer:,} matched group C structures remain reserved for internal transfer.
        Shared connectivity and citations prevent treating C as external validation.
    """)

    report.h2("Molecular representations")
    features = tables["feature_qc"]
    labels = {
        "FS01": "RDKit physicochemical descriptors",
        "FS04": "MACCS keys",
        "FS05": "Chiral radius-2 Morgan bits",
        "FS07": "FS01 descriptors plus FS05 bits",
    }
    report.table(
        features[["feature_set", "columns", "unique_feature_rows"]].assign(
            Representation=features["feature_set"].map(labels)
        ).rename(columns={"feature_set": "Set", "columns": "Columns",
                          "unique_feature_rows": "Distinct vectors"}),
        f"Feature quality control across the shared {features['rows'].iloc[0]:,}-structure index.",
    )
    report.md("""
        Different structures can share exact feature vectors.
        Grouping therefore uses structural relationships and vector equality.
        Model inputs exclude outcomes, source metadata and PubChem assay properties.
    """)


def validation_sections(report, tables, figure, settings):
    split = tables["split_qc"]
    shared = one(split.query(
        "design == 'holdout' and metric == 'shared_keys' and detail == 'reference_token'"
    ))
    largest = one(split.query(
        "partition == 'holdout' and metric == 'largest_component' and detail == 'scaffold_component'"
    ))
    report.h2("Validation and leakage control")
    report.md(f"""
        Five scaffold-grouped folds supplied the primary development estimates.
        Groups keep related forms and exact vectors together across all representations.
        Primary folds also group shared nonempty Bemis–Murcko scaffolds.
        Secondary grouped random folds can share scaffolds.
        Exact matching cannot exclude all near neighbors or unresolved tautomer relations.

        The held-out partition was not drawn at random. Five scaffold-grouped candidate splits
        were generated and the one whose class counts deviated least from the target fraction
        was kept, using the labels. It is therefore the most class-balanced of five candidates.

        The held-out partition is structurally separated by these rules.
        One group accounts for {largest['count']:,} holdout structures.
        Development and holdout share {shared['count']} reference tokens.
        Neither grouping scheme establishes independence by study.
    """)
    report.h2("Baseline and nested comparison")
    baselines = tables["baseline_metrics"].query(
        "scope == 'pooled' and design == 'scaffold' and (model != 'prior' or representation == 'FS01')"
    )
    columns = {"model": "Procedure", "representation": "Features", "brier_score": "Brier",
               "roc_auc": "ROC-AUC", "average_precision": "Average precision", "mcc": "MCC",
               "sensitivity": "Sensitivity", "specificity": "Specificity"}
    metrics_table(report, baselines, columns, "Baseline scaffold out-of-fold metrics.",
                  digits=4, collapsed=True)
    prior = one(baselines.query("model == 'prior'"))
    logistic = one(baselines.query("model == 'logistic' and representation == 'FS07'"))
    random = one(tables["baseline_metrics"].query(
        "scope == 'pooled' and design == 'random' and model == 'logistic' and representation == 'FS07'"
    ))
    paired = tables["paired_brier"]
    report.md(f"""
        Scaffold Brier fell from {prior.brier_score:.4f} for training-fold prevalence
        to {logistic.brier_score:.4f} for FS07 logistic regression.
        The same logistic procedure scored {random.brier_score:.4f} under grouped random validation.
        Class weighting improved specificity at the cost of sensitivity.
        Paired intervals for ordinary FS01 and FS04 logistic comparisons included zero.
        The FS05 interval was sensitive to the bootstrap seed.
    """)
    report.table(paired[["candidate", "delta_brier", "ci_lower", "ci_upper"]],
                 "Paired baseline Brier differences versus FS07 logistic.", digits=4, collapsed=True)

    # Descriptive, added 2026-12-28 after the repository audit (SCI-101). Between prevalence
    # and a fitted model there was no reference point, so a reader could not judge the gain.
    descriptors = tables["descriptor_baselines"]
    best_descriptor = descriptors.iloc[0]
    nested_all = tables["nested_comparison"]
    selected = one(nested_all.query("model == 'svm' and representation == 'FS05'"))
    report.md(f"""
        **A descriptor on its own is the missing reference point.** Prevalence and a fitted
        model were the only two rows above, so the size of the gain could not be read. Each of
        the {len(descriptors)} FS01 descriptors was therefore used raw as a ranking score, with
        nothing fitted, no fold and no threshold. **{best_descriptor.descriptor} alone reaches
        ROC-AUC {best_descriptor.roc_auc:.4f}** on the same {int(best_descriptor.n):,}
        development structures, against {selected.roc_auc:.4f} for the selected
        {selected.model.upper()} on {selected.representation} and
        {nested_all.roc_auc.max():.4f} for the best of the {len(nested_all)} nested
        combinations. The sign of each descriptor was chosen so that ROC-AUC is at least 0.5,
        which uses one bit of label information and is the most generous reading of a no-model
        baseline.

        A raw descriptor is not a probability, so it has no Brier score and cannot enter the
        table above, which is ranked by Brier. This comparison is descriptive: it was added
        after the comparison was released, it fits nothing and it selects nothing.
    """)
    report.table(
        descriptors[["descriptor", "sign", "roc_auc", "average_precision"]].rename(
            columns={"descriptor": "Descriptor", "sign": "Sign", "roc_auc": "ROC-AUC",
                     "average_precision": "Average precision"}),
        f"Each FS01 descriptor used raw as a score for BBB+, on {int(best_descriptor.n):,} "
        f"development structures ({int(best_descriptor.n_positive):,} positive). Nothing is "
        f"fitted. Source: `results/descriptor_baselines.tsv`.", digits=4, collapsed=True)
    figure("baseline_scaffold", "Scaffold-grouped baseline diagnostics.", code=["baseline_comparison"])
    figure("baseline_random", "Grouped random baseline diagnostics.", code=["baseline_comparison"])

    nested = tables["nested_comparison"]
    n_better = (nested["delta_brier"] < 0).sum()
    n_below_zero = (nested["ci_upper"] < 0).sum()
    report.md(f"""
        Nested validation compared {len(nested)} algorithm and representation combinations.
        Three grouped inner folds selected settings by mean Brier loss.
        Calibration used a separate three-way grouping within inner training.
        Preprocessing and selection stayed inside the relevant training partitions.
        Outer scoring reused the baseline scaffold folds.

        {n_better} candidates had lower observed Brier than FS07 logistic.
        {n_below_zero} of those {len(nested)} paired intervals stayed below zero, **with no
        adjustment for the {len(nested)} simultaneous comparisons**: about one interval in
        twenty excludes zero by chance alone, and the weakest of the {n_below_zero} has an
        upper bound of {nested.loc[nested.ci_upper < 0, 'ci_upper'].max():+.5f}, which any
        adjustment would push across zero.
        None matched its specificity at the 0.5 cutoff.
    """)
    metrics_table(report, nested, columns | {"delta_brier": "Δ Brier", "ci_lower": "95% lower",
                                              "ci_upper": "95% upper"},
                  "Full nested grid versus FS07 logistic.", digits=4, collapsed=True)
    figure("nested_comparison", "Nested development differences versus FS07 logistic.")

    shortlist = tables["model_comparison"]
    metrics_table(report, shortlist, columns | {"log_loss": "Log loss", "fp": "False positives",
                                                "fn": "False negatives"},
                  "Shortlist on identical strict development rows at 0.5.", digits=4)
    contrasts = tables["model_contrasts"]
    direct = one(contrasts.query("first == 'svm_FS05' and second == 'extra_FS04'"))
    unc = settings["uncertainty"]["uncertainty"]
    report.md(f"""
        SVM minus Extra Trees was {direct.brier_first_minus_second:+.5f} Brier.
        The paired {unc['confidence']:.0%} interval ran from {direct.ci_lower:+.5f} to {direct.ci_upper:+.5f}.
        This interval establishes neither superiority nor equivalence.
        Intervals use {unc['replicates']:,} paired component resamples within folds, seed {unc['seed']}.
        They condition on fixed predictions and omit refitting and selection uncertainty.
        They also lack multiplicity adjustment.

        The ranking above is by Brier loss, which mixes discrimination and calibration.
        On discrimination alone the order differs: the highest nested ROC-AUC is
        {nested.roc_auc.max():.4f}, from
        {one(nested.loc[nested.roc_auc == nested.roc_auc.max()]).model}/{one(nested.loc[nested.roc_auc == nested.roc_auc.max()]).representation},
        against {one(nested.query("model == 'svm' and representation == 'FS05'")).roc_auc:.4f}
        for the SVM on FS05 that the Brier criterion put first.
    """)
    report.table(contrasts, "All six exploratory shortlist contrasts.", digits=4, collapsed=True)


def diagnostic_sections(report, tables, figure, negatives):
    report.h2("Calibration")
    calibration = tables["calibration"]
    rf = one(calibration.query("model == 'rf' and representation == 'FS04'"))
    extra = one(calibration.query("model == 'extra' and representation == 'FS04'"))
    logistic = one(calibration.query("model == 'logistic' and representation == 'FS01'"))
    reliability = one(tables["reliability_bins"].query(
        "model == 'rf' and representation == 'FS04' and lower == 0.8"
    ))
    report.md(f"""
        Calibration diagnostics cover {len(calibration)} frozen development procedures.
        Brier measures mean squared probability error. Log loss penalizes confident mistakes.
        Expected calibration error averages absolute bin gaps, weighted by bin size.

        Extra Trees FS04 had the lowest log loss: {extra.log_loss:.4f}.
        Random Forest FS04 had the lowest ten-bin calibration error: {rf.ece:.4f}.
        With 20 bins, logistic FS01 led: {logistic.ece_20:.4f} versus {rf.ece_20:.4f} for that forest.
        In the forest’s 0.80–0.90 bin, mean probability was {reliability.mean_probability:.1%};
        {reliability.observed_rate:.1%} of {reliability.n:,} structures were labeled BBB+.
        These are benchmark frequencies under the selected cohort.
    """)
    figure("reliability", "Reliability diagrams from frozen scaffold out-of-fold predictions. "
                          "Circle area is the number of structures in the bin, with three "
                          "reference sizes in the legend: a point far from the diagonal may "
                          "rest on ten structures or on a thousand.")

    report.h2("Matched training expansion")
    eligible = tables["expansion_qc"].query("metric == 'expanded_only_structures' and detail == 'eligible'")
    expansion = tables["expansion_comparison"]
    report.md(f"""
        Only training cohorts changed; strict outer validation rows stayed identical.
        Structural exclusions left {eligible['count'].min():,}–{eligible['count'].max():,}
        eligible additions per fold. The eligibility audit removed additions bridging frozen partitions.
        Inner groups changed after adding structures, so retuning contributes to differences.
        Only logistic improved observed Brier. All four paired intervals included zero.
        The additions themselves were not scored.
    """)
    metrics_table(report, expansion,
                  {"model": "Procedure", "representation": "Features", "strict_brier_score": "Strict Brier",
                   "expanded_brier_score": "Expanded Brier", "delta_brier": "Δ Brier",
                   "ci_lower": "95% lower", "ci_upper": "95% upper"},
                  "Paired Brier differences: expanded minus strict training.", digits=4)

    report.h2("Applicability and abstention")
    access = tables["applicability"].query("model == 'svm' and representation == 'FS05'")
    confidence = one(access.query("axis == 'confidence' and minimum == 0.8"))
    similarity = one(access.query("axis == 'similarity' and minimum == 0.3"))
    low_band = one(tables["similarity_bands"].query("model == 'svm' and lower == 0"))
    grid = tables["abstention"].query("min_similarity > 0 and min_confidence > 0.5")
    joint = one(grid.query("model == 'svm' and min_similarity == 0.3 and min_confidence == 0.8"))
    lower_negative = (grid["negative_coverage"] < grid["positive_coverage"]).sum()
    report.md(f"""
        Applicability uses the nearest training FS05 fingerprint by Tanimoto similarity.
        Median similarity was 0.419. Only {low_band.n} structures fell below 0.20.
        Error did not change monotonically across similarity bands.

        For SVM, confidence ≥ 0.80 retained {confidence.n:,} structures.
        Error among them was {confidence.error_rate:.1%}.
        Only {confidence.n_negative}/{negatives} negatives remained.
        Similarity ≥ 0.30 kept {similarity.n:,}, including {similarity.n_negative} negatives.
        Requiring both kept {joint.n_accepted:,} structures and {joint.negative_coverage:.1%} of negatives.
        Errors were {joint.error_accepted:.1%} among retained rows and {joint.error_rejected:.1%} among rejected rows.

        Negative coverage was lower in {lower_negative}/{len(grid)} joint-filter settings.
        Asymmetric confidence minima recovered negatives but often admitted more false negatives.
        The settings reuse one development cohort. Changes in retained populations affect comparisons.
        No automatic abstention rule was adopted.
    """)
    figure("applicability",
           "Development Brier loss versus coverage under separate filters. The two panels are "
           "not comparable evidence. The left filter uses similarity to the training structures, "
           "which is independent of the model's output. The right filter uses the model's own "
           "predicted confidence, so its falling curve is partly arithmetic: discarding the rows "
           "where a model is unsure lowers its mean squared probability error whatever its skill.")

    report.h2("Interpretation and its limits")
    bits = tables["morgan_bits"].query("n_structures > 0")
    replay = tables["nonlinear_replay"]
    report.md(f"""
        Logistic SHAP ranked heavy atom count, hydrogen bond donors and calculated logP highly.
        Correlated descriptors can share or offset attribution.
        Of {len(bits):,} active Morgan bits, {(bits['n_identifiers'] > 1).sum():,}
        represented multiple sparse identifiers.
        All twelve leading logistic bits had this ambiguity.

        The {len(replay)} nonlinear replays reproduced validation probabilities exactly.
        The two forests shared eight of their ten leading MACCS keys.
        SVM and logistic regression shared two leading Morgan bits in their respective top tens.
        Tree SHAP explains uncalibrated probabilities. Logistic SHAP explains log odds.
        SVM permutation measures the change in calibrated Brier loss.
        These rankings do not establish causal features or transport mechanisms.
    """)
    figure("morgan_collisions", "Logistic Morgan bit importance, prevalence and folding collisions. "
                                "Each row names the most common substructure folded into the bit, "
                                "as a SMARTS fragment with its radius, from "
                                "`results/morgan_environments.tsv`. A folded bit has no single "
                                "meaning: the third panel counts how many substructures share it.")
    figure("importance_ranks", "Within-model ranks for forests, SVM and logistic regression. "
                               "MACCS rows carry the key definition from "
                               "`results/maccs_dictionary.tsv`; Morgan rows carry the number of "
                               "substructures folded into the bit, because a Morgan bit has no "
                               "name of its own.")


def evidence_section(report, tables):
    report.h2("Phase 6: evidence and deferrals")
    inventory = one(tables["evidence_inventory"].query("scope == 'all'"))
    overlap = one(tables["regression_overlap"].query("fold == 'all'"))
    supplement = tables["supplement_linkage"].set_index("status")["count"]
    report.h3("Experimental logBB")
    report.md(f"""
        The categorical file had {inventory.numeric_logbb:,} numeric logBB aggregates
        across {inventory.numeric_components} structural components.
        The pinned numerical file matched {overlap.unique_exact} of those identities exactly.
        All exact matches agreed on value and reference set.
        {overlap.numeric_without_exact_link} identities remained unresolved.
        Agreement between releases does not create independent observations.

        The literature screen covered {inventory.numeric_reference_tokens} reference codes.
        Its supplement matched {supplement['exact']} of {supplement.sum()} R47-only structures exactly.
        The dated trace `reports/r47_trace.md` records 103 upstream citations for R47, seven of
        them also cited directly, and a 15-source follow-up that found incompatible or
        unresolved experimental contexts. Those three counts are quoted from that record and
        are not recomputed here.
        No comparable set of structure-linked primary measurements was verified.
        Experimental regression was deferred on December 20.
        Benchmarking published aggregates requires a separate decision.
    """)

    pampa = one(tables["pampa_coverage"])
    mixed = sum(pampa[f"active_sids_fold_{fold}"] > 0 and pampa[f"inactive_sids_fold_{fold}"] > 0
                for fold in range(5))
    report.h3("PAMPA-BBB passive permeability")
    report.md(f"""
        NCATS AID 1845228 measures permeability across an artificial membrane.
        It has no endothelial uptake or efflux machinery.
        The historical audit found {pampa.exact_structures} exact development matches:
        {pampa.exact_active} active and {pampa.exact_inactive} inactive.
        Only {mixed} of five existing folds contained both designations.

        The identity-only gate confirmed {pampa.source_sids} deposited SIDs across {pampa.source_cids} CIDs.
        The gate record `reports/pampa_overlap_gate.md`, and the `overlap_qc.tsv` it points to,
        report 15 SIDs connected to the sealed holdout, incomplete tautomer enumeration on six
        assay SIDs, nine development structures and four holdout structures, and zero
        candidates cleared. Those five counts are quoted from that dated record; they are not
        recomputed when this report is built.
        Expanded outcome access remains disabled.
        The user deferred that audit on December 21.
        The original limited audit remains descriptive evidence.
    """)

    report.h3("ABCB1 / P-glycoprotein")
    report.md("""
        The Metrabase manual documents the v1.0 schema.
        Archives advertise v1.1, but no corresponding dump was verified.
        The source paper and supplement schema describe candidate transporter evidence.
        ABCB1-specific supplement records were uninspected.
        The primary methods and citation-to-import mapping remain unverified.
        Substrate and inhibitor calls remain separate from directional BBB transport.
        The user deferred ABCB1 modelling on December 21.
        No ABCB1 labels or model were adopted.
    """)


def appendix(report, project, manifest, hashes, session, frozen):
    report.h2("Appendix: reproducibility")
    report.h3("Outputs and render command")
    report.md("""
        From `BBB_permeability/`, using the shared `report` environment, run:

        ```sh
        python ../scripts/reporting/bbb_report.py --project .
        ```

        The command renders `reports/report.html`.
        The same run writes `reports/session_info.txt` and `reports/report_inputs.tsv`.
        The report can be opened offline. External links are citations only.
        It uses accepted aggregates and existing plots.
        No model, prediction file, compound table or holdout manifest is opened.
    """)
    report.h3("Frozen source and model identifiers")
    report.md(f"""
        B3DB base snapshot: `75dab1cc607bb7a03f3de5c576cffd223e767844`.
        Shortlist MLflow run: `{frozen.shortlist_run}`.
        Frozen-model MLflow run: `{frozen.run_id}`.
        The digests below come from the accepted freeze manifest.
        Rendering does not reverify the frozen scientific files themselves.
    """)
    report.table(pd.DataFrame({
        "Artifact": ["Estimator", "Policy", "Development manifest", "FS05 matrix"],
        "Recorded SHA-256": [frozen.estimator_sha256, frozen.policy_sha256,
                             frozen.development_sha256, frozen.matrix_sha256],
    }), "Recorded lineage of the frozen estimator.", collapsed=True)
    report.h3("Python session and analysis environments")
    report.code(session, collapsed=True, summary="Show Python session")
    report.md("""
        The session describes the renderer. Analysis environments are listed
        separately in the input manifest, with their Linux locks.
    """)
    for path in manifest["environments"]:
        if path.endswith(".yaml"):
            report.code((project / path).read_text(encoding="utf-8"), "yaml",
                        collapsed=True, summary=f"Show {path}")

    report.h3("Configuration")
    for path in ["config/report.yaml", *manifest["configuration"]]:
        report.code((project / path).read_text(encoding="utf-8"), "yaml",
                    collapsed=True, summary=f"Show {path}")
    report.h3("Report input hashes")
    report.table(hashes, "SHA-256 of the explicit render inputs.", collapsed=True)


def render(report, project, manifest, tables, hashes, session, settings):
    frozen = one(tables["binary_freeze"])
    primary = one(tables["model_comparison"].query("model == 'svm' and representation == 'FS05'"))
    holdout = one(tables["split_qc"].query("partition == 'holdout' and metric == 'structures'"))
    negatives = primary.tn + primary.fp
    plots = {Path(path).stem: project / path for path in manifest["figures"]}

    def figure(name, caption, **kwargs):
        report.figure(plots[name], caption, **kwargs)

    report.h2("Executive findings")
    report.md("""
        > Progress report through the accepted Phase 6 evidence reviews.
        > Phase 6 remains open. Phase 7 evaluation is unauthorized.
        > This report does not mark Phase 8 completion.
    """)
    report.kpis([(f"{frozen.expected_rows:,}", "Strict development structures"),
                 (f"{primary.brier_score:.5f}", "SVM development Brier"),
                 (f"{primary.specificity:.1%}", "SVM development specificity at 0.5"),
                 (f"{holdout['count']:,}", "Structures in the sealed holdout")])
    report.md(f"""
        RBF SVM with FS05 had the lowest observed development Brier.
        Its difference from Extra Trees was small and uncertain.
        SVM sensitivity was {primary.sensitivity:.1%}.
        It called {primary.fp} of {negatives} negatives BBB+.
        Linkage favored BBB+ and shifted the benchmark population.
        Training expansion gave no clear benefit.
        Confidence filtering disproportionately withheld negatives.
        The supplementary evidence reviews support deferrals.
    """)
    cohort_sections(report, tables)
    validation_sections(report, tables, figure, settings)
    diagnostic_sections(report, tables, figure, negatives)

    report.h2("Frozen primary model")
    report.md(f"""
        On December 20, the user selected RBF SVM / FS05.
        `{frozen.version}` was fitted once on {frozen.expected_rows:,} strict development structures
        across {frozen.expected_groups:,} groups.
        Grouped tuning selected C = {frozen.C:g} and gamma = {frozen.gamma:g}.
        Sigmoid calibration used grouped out-of-fold decision scores.
        Serialization preserved development probabilities exactly.
        That check demonstrates storage parity.

        The approved rule uses the class-1 probability from `predict_proba`.
        Call BBB+ at p ≥ {frozen.threshold:g}, and BBB− otherwise.
        Report max(p, 1−p) and nearest training FS05 Tanimoto.
        Invalid inputs are errors. Valid inputs have no automatic abstention.
        The estimator accepts FS05 vectors. The inference wrapper remains future work.
        Do not refit this frozen version.
    """)
    evidence_section(report, tables)

    report.h2("Limitations and next decisions")
    report.md("""
        B3DB labels mix underlying experimental contexts.
        Linkage and class imbalance limit transportability.
        Shared references limit claims of study-level independence.
        Some structural relationships remain unresolved.
        Development rankings are conditional on the studied cohort and procedures.
        Calibration here cannot establish the probability of human brain exposure.

        Next, obtain approval for further Phase 6 work and closure.
        New endpoint proposals need comparable provenance and explicit eligibility rules.
        Phase 7 requires separate approval before evaluating the sealed holdout.
        Any authorized test must preserve the frozen model and decision rule.
        Registry and end-to-end reproduction remain subsequent work.
    """)

    report.h2("Citations and decision records")
    report.md("""
        - Meng et al. (2021). [B3DB, a curated BBB permeability dataset](https://doi.org/10.1038/s41597-021-01069-5).
        - [PubChem](https://pubchem.ncbi.nlm.nih.gov/) supplied the structure identity checks.
        - Radchenko et al. (2020). [Brain distribution dataset underlying R47](https://doi.org/10.3390/molecules25245901).
        - Kato et al. [PAMPA-BBB study](https://pmc.ncbi.nlm.nih.gov/articles/PMC10722238/) and [NCATS deposit](https://pubchem.ncbi.nlm.nih.gov/bioassay/1845228).
        - Mak et al. (2015). [Metrabase](https://doi.org/10.1186/s13321-015-0083-5).

        `reports/decisions.md` records the binary freeze and three deferrals.
        `reports/selection_audit.md`, `reports/validation.md` and `reports/nested_validation.md`
        document cohort construction and development comparisons.
        `reports/r47_trace.md`, `reports/pampa_overlap_gate.md` and `reports/abcb1_manual_methods.md`
        preserve the supporting evidence and review limits.
    """)
    appendix(report, project, manifest, hashes, session, frozen)


def main():
    parser = argparse.ArgumentParser(description="Render the BBB progress report from accepted aggregates.")
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("reports"),
                        help="Absolute path or path relative to the project (default: reports).")
    args = parser.parse_args()
    project = args.project.resolve()
    output = project / args.output_dir
    config = yaml.safe_load((project / "config/report.yaml").read_text(encoding="utf-8"))
    manifest = config["inputs"]
    # Resampling counts belong to the config that produced the intervals, never to prose.
    settings = {
        Path(path).stem: yaml.safe_load((project / path).read_text(encoding="utf-8"))
        for path in manifest["configuration"]
    }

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
        "Blood–brain barrier permeability",
        subtitle="Development results and evidence feasibility",
        date=config["date"],
        code_files=[project / path for path in manifest["figure_code"]],
    )
    tables = {Path(path).stem: pd.read_csv(project / path, sep="\t") for path in manifest["tables"]}
    session = "\n".join([
        f"Python: {platform.python_implementation()} {platform.python_version()}",
        f"Platform: {platform.system()} {platform.machine()}",
        *(f"{package}: {version(package)}" for package in ("pandas", "Markdown", "PyYAML")),
    ]) + "\n"
    render(report, project, manifest, tables, hashes, session, settings)
    output.mkdir(parents=True, exist_ok=True)
    report.write(output / "report.html")
    (output / "session_info.txt").write_text(session, encoding="utf-8")
    hashes.to_csv(output / "report_inputs.tsv", sep="\t", index=False)


if __name__ == "__main__":
    main()
