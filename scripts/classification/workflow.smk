# ============================================================
# Shared Snakemake workflow: binary classification from an expression matrix, plus optional
# clustering, enrichment and copy-number modules. A project folder holds only config.yaml and a
# Snakefile:
#
#   configfile: "config.yaml"
#   SCRIPTS = "../scripts/classification"      # this folder, relative to the project
#   include: f"{SCRIPTS}/workflow.smk"
#   rule all:
#       input: rules.all_outputs.input
#
# Every model in `models:` and every enabled module gets its own outputs, named after its id.
# Raw inputs are read from $DATA/<input.dir>/ (never stored in the repository).
# `script:` and `conda:` paths below are relative to this file; input/output paths are relative
# to the project folder.
# ============================================================
import os

ENV = "envs/ml.yaml"
# The report environment is shared by every project of the repository.
ENV_REPORT = "../envs/report.yaml"
RAW = os.path.join(os.environ["DATA"], config["input"]["dir"])

MODELS = list(config["models"])
MODULES = config.get("modules", {})

# Sourced at runtime by every R step, so they must be rule inputs: Snakemake's `code` trigger
# only sees the `script:` file itself.
COMMON = f"{SCRIPTS}/00_common.R"
# inputs/tcga.R is sourced by the Firehose adapter and by 08_copy_number.R.
ADAPTER_HELPERS = (
    [f"{SCRIPTS}/inputs/tcga.R"] if config["input"]["format"] == "firehose_rsem" else []
)


def enabled(module):
    return MODULES.get(module, {}).get("enabled", False)


def has_gene_weights(mcfg):
    """Methods whose fitted model gives one weight per feature (written to <model>_genes.tsv)."""
    if mcfg["method"] == "svm":
        return mcfg.get("kernel", "linear") == "linear"
    return mcfg["method"] in {"random_forest", "glmnet", "pamr", "xgboost", "dlda"}


GENE_MODELS = [m for m in MODELS if has_gene_weights(config["models"][m])]
PLAIN_MODELS = [m for m in MODELS if m not in GENE_MODELS]
CLUSTERING = MODULES["clustering"]["methods"] if enabled("clustering") else []


def one_of(ids):
    return "|".join(ids) if ids else "^$"


# Every R step reads `snakemake@config` at runtime through 00_common.R, so Snakemake's `code`
# trigger cannot see a changed setting. Each rule therefore declares the config subset its
# script actually reads as `params: settings`, which makes the `params` trigger fire on a real
# change and leaves every other rule alone. 00_common.R checks that the subset still equals the
# config, so the declaration cannot drift from what the script reads.
def settings(*keys, model=None):
    chosen = {key: config.get(key) for key in keys}
    if model is not None:
        chosen["model"] = config["models"][model]
    return chosen


def module_settings(name):
    return {"module": MODULES.get(name, {})}


def raw_input_files():
    """Raw files of the input adapter, by role (expression, samples, features)."""
    icfg = config["input"]
    files = {"expression": os.path.join(RAW, icfg["expression"])}
    for role in ("samples", "features"):
        if isinstance(icfg.get(role), dict) and "file" in icfg[role]:
            files[role] = os.path.join(RAW, icfg[role]["file"])
    return files


MODULE_OUTPUTS = {
    "clustering": expand("results/clustering/{method}_assignments.tsv", method=CLUSTERING),
    "enrichment": ["results/enrichment/reactome.tsv"],
    "copy_number": ["results/copy_number/per_sample.tsv"],
    "design": ["results/design/covariate_confounding.tsv"],
    "repeated_splits": ["results/repeated_splits/per_split.tsv"],
    "composition": ["results/composition/performance.tsv"],
}


# Every final output. Snakemake takes the default target from the project's Snakefile, which
# therefore defines `rule all` with `input: rules.all_outputs.input`.
rule all_outputs:
    input:
        "results/classification/model_comparison.tsv",
        "results/baselines/baselines.tsv",
        *[f for m, files in MODULE_OUTPUTS.items() if enabled(m) for f in files],
        "reports/sessionInfo.txt",
        "reports/report.html",


# ------------------------------------------------------------
# 01: raw input -> the three files of the input contract (adapter inputs/<format>.R)
# ------------------------------------------------------------
rule prepare:
    input:
        **raw_input_files(),
        adapter=f"{SCRIPTS}/inputs/{config['input']['format']}.R",
        common=COMMON,
        helpers=ADAPTER_HELPERS,
    output:
        expression="data/expression.rds",
        samples="data/samples.csv",
        features="data/features.csv",
    params:
        settings=settings("input", "classes", "seed"),
    conda:
        ENV
    log:
        "logs/prepare.log",
    script:
        "01_prepare.R"


# ------------------------------------------------------------
# 02: group-level train/test split + feature ranking on the training set
# ------------------------------------------------------------
rule split:
    input:
        expression=rules.prepare.output.expression,
        samples=rules.prepare.output.samples,
        features=rules.prepare.output.features,
        common=COMMON,
    output:
        split="data/train_test_split.csv",
        ranking="results/classification/bss_wss_ranking_train.tsv",
    params:
        settings=settings("split", "classes", "seed"),
    conda:
        ENV
    log:
        "logs/split.log",
    script:
        "02_split.R"


# ------------------------------------------------------------
# 03: descriptive feature ranking on the full cohort + heatmap
# ------------------------------------------------------------
rule feature_selection:
    input:
        expression=rules.prepare.output.expression,
        samples=rules.prepare.output.samples,
        features=rules.prepare.output.features,
        common=COMMON,
    output:
        top_genes="results/feature_selection/top_genes_full_cohort.tsv",
        heatmap="plots/feature_selection/heatmap_top_genes.png",
    params:
        settings=settings("feature_selection", "classes", "feature_name", "seed"),
    conda:
        ENV
    log:
        "logs/feature_selection.log",
    script:
        "03_feature_selection.R"


# ------------------------------------------------------------
# 04: one job per model. Every method runs the same script, which sources the method's file in
# models/; methods with per-feature weights also write <model>_genes.{tsv,png}.
# ------------------------------------------------------------
def method_file(wildcards):
    return f"{SCRIPTS}/models/{config['models'][wildcards.model]['method']}.R"


CLASSIFY_INPUT = dict(
    expression=rules.prepare.output.expression,
    features=rules.prepare.output.features,
    split=rules.split.output.split,
    ranking=rules.split.output.ranking,
    method=method_file,
    common=COMMON,
)


def classify_settings(wildcards):
    return settings("evaluation", "classes", "feature_name", "seed", model=wildcards.model)
CLASSIFY_OUTPUT = dict(
    model="data/models/{model}.rds",
    predictions="results/classification/{model}_predictions.tsv",
    metrics="results/classification/{model}_metrics.tsv",
    confusion="results/classification/{model}_confusion_matrix.tsv",
    confusion_plot="plots/classification/{model}_confusion_matrix.png",
)


rule classify:
    input:
        **CLASSIFY_INPUT,
    output:
        **CLASSIFY_OUTPUT,
    params:
        settings=classify_settings,
    wildcard_constraints:
        model=one_of(PLAIN_MODELS),
    conda:
        ENV
    log:
        "logs/classification/{model}.log",
    script:
        "04_classification.R"


rule classify_with_genes:
    input:
        **CLASSIFY_INPUT,
    output:
        **CLASSIFY_OUTPUT,
        genes="results/classification/{model}_genes.tsv",
        genes_plot="plots/classification/{model}_genes.png",
    params:
        settings=classify_settings,
    wildcard_constraints:
        model=one_of(GENE_MODELS),
    conda:
        ENV
    log:
        "logs/classification/{model}.log",
    script:
        "04_classification.R"


# ------------------------------------------------------------
# 05: comparison of every model: metrics, group bootstrap intervals, pairwise tests (McNemar,
# DeLong), calibration and misclassified samples
# ------------------------------------------------------------
rule compare_models:
    input:
        metrics=expand("results/classification/{model}_metrics.tsv", model=MODELS),
        predictions=expand("results/classification/{model}_predictions.tsv", model=MODELS),
        common=COMMON,
    output:
        comparison="results/classification/model_comparison.tsv",
        bootstrap="results/classification/bootstrap_ci.tsv",
        pairwise="results/classification/pairwise_tests.tsv",
        errors="results/classification/misclassified_samples.tsv",
        comparison_plot="plots/classification/model_comparison.png",
        roc_plot="plots/classification/roc_curves.png",
        calibration_plot="plots/classification/calibration.png",
        errors_plot="plots/classification/misclassified_samples.png",
    params:
        settings=settings("evaluation", "models", "classes", "group_name", "seed"),
    conda:
        ENV
    log:
        "logs/compare_models.log",
    script:
        "05_compare_models.R"


# ------------------------------------------------------------
# 06 (module clustering): one job per clustering method
# ------------------------------------------------------------
rule clustering:
    input:
        expression=rules.prepare.output.expression,
        samples=rules.prepare.output.samples,
        top_genes=rules.feature_selection.output.top_genes,
        common=COMMON,
    output:
        assignments="results/clustering/{method}_assignments.tsv",
        contingency="results/clustering/{method}_contingency.tsv",
        clusplot="plots/clustering/{method}_clusplot.png",
    params:
        settings={**settings("classes", "seed"), **module_settings("clustering")},
    wildcard_constraints:
        method=one_of(CLUSTERING),
    conda:
        ENV
    log:
        "logs/clustering/{method}.log",
    script:
        "06_clustering.R"


# ------------------------------------------------------------
# 07 (module enrichment): Reactome enrichment of the top features
# ------------------------------------------------------------
rule enrichment:
    input:
        features=rules.prepare.output.features,
        expression=rules.prepare.output.expression,
        top_genes=rules.feature_selection.output.top_genes,
        common=COMMON,
    output:
        table="results/enrichment/reactome.tsv",
        summary="results/enrichment/reactome_sensitivity.tsv",
        variants="results/enrichment/reactome_variants.tsv",
        dotplot="plots/enrichment/reactome_dotplot.png",
        emapplot="plots/enrichment/reactome_emapplot.png",
    params:
        settings=module_settings("enrichment"),
    conda:
        ENV
    log:
        "logs/enrichment.log",
    script:
        "07_enrichment.R"


# ------------------------------------------------------------
# 08 (module copy_number, TCGA Firehose only): copy-number segments
# ------------------------------------------------------------
rule copy_number:
    input:
        copy_number=os.path.join(RAW, MODULES.get("copy_number", {}).get("file", "")),
        common=COMMON,
        helpers=f"{SCRIPTS}/inputs/tcga.R",
    output:
        per_sample="results/copy_number/per_sample.tsv",
        fga_plot="plots/copy_number/fraction_genome_altered.png",
    params:
        settings={**settings("classes"), **module_settings("copy_number")},
    conda:
        ENV
    log:
        "logs/copy_number.log",
    script:
        "08_copy_number.R"


# ------------------------------------------------------------
# 09: descriptive baselines. Added after the models were released, so it is deliberately
# downstream of nothing: no rule reads its outputs except the report, and a change here can
# never retrigger a model. config.yaml is an input, so editing `baselines:` reruns this rule.
# ------------------------------------------------------------
rule baselines:
    input:
        expression=rules.prepare.output.expression,
        samples=rules.prepare.output.samples,
        features=rules.prepare.output.features,
        split=rules.split.output.split,
        ranking=rules.split.output.ranking,
        common=COMMON,
    output:
        baselines="results/baselines/baselines.tsv",
        scan="results/baselines/single_feature_scan.tsv",
        top_single="results/baselines/top_single_features.tsv",
    params:
        settings=settings("baselines", "classes", "feature_name", "seed"),
    conda:
        ENV
    log:
        "logs/baselines.log",
    script:
        "09_baselines.R"


# ------------------------------------------------------------
# 11: the whole comparison repeated on fresh group-level splits. The slowest rule here, and a
# leaf like the two above: only the report reads it, and the released split is not among the
# replicates.
# ------------------------------------------------------------
rule repeated_splits:
    input:
        expression=rules.prepare.output.expression,
        samples=rules.prepare.output.samples,
        features=rules.prepare.output.features,
        methods=sorted({f"{SCRIPTS}/models/{m['method']}.R" for m in config["models"].values()}),
        common=COMMON,
    output:
        per_split="results/repeated_splits/per_split.tsv",
        summary="results/repeated_splits/summary.tsv",
        plot="plots/repeated_splits/balanced_accuracy.png",
    params:
        settings={
            **settings("models", "classes", "split", "evaluation", "group_name", "seed"),
            **module_settings("repeated_splits"),
        },
    conda:
        ENV
    log:
        "logs/repeated_splits.log",
    script:
        "11_repeated_splits.R"


# ------------------------------------------------------------
# 10: technical confounding. Reads the saved predictions and the covariates encoded in the
# sample id; fits nothing. A leaf: only the report reads its outputs, so it can never change
# a model or a split.
# ------------------------------------------------------------
# ------------------------------------------------------------
# 12: composition adjustment. Each marker-set axis is regressed out of every feature with
# training-set coefficients, then the ranking and all models are refitted on the adjusted data.
# A leaf, like the two rules above: only the report reads it. The `none` variant must return the
# released metrics, and the script stops if it does not.
# ------------------------------------------------------------
rule composition:
    input:
        expression=rules.prepare.output.expression,
        samples=rules.prepare.output.samples,
        features=rules.prepare.output.features,
        split=rules.split.output.split,
        comparison=rules.compare_models.output.comparison,
        methods=sorted({f"{SCRIPTS}/models/{m['method']}.R" for m in config["models"].values()}),
        common=COMMON,
    output:
        performance="results/composition/performance.tsv",
        axis_summary="results/composition/axis_summary.tsv",
        plot="plots/composition/balanced_accuracy.png",
    params:
        settings={
            **settings("models", "classes", "evaluation", "baselines", "seed"),
            **module_settings("composition"),
        },
    conda:
        ENV
    log:
        "logs/composition.log",
    script:
        "12_composition.R"


rule design:
    input:
        samples=rules.prepare.output.samples,
        split=rules.split.output.split,
        predictions=expand("results/classification/{model}_predictions.tsv", model=MODELS),
        common=COMMON,
    output:
        covariates="results/design/covariate_confounding.tsv",
        mixed="results/design/mixed_level_models.tsv",
    params:
        settings={**settings("classes"), **module_settings("design")},
    conda:
        ENV
    log:
        "logs/design.log",
    script:
        "10_design.R"


rule session_info:
    input:
        common=COMMON,
        methods=sorted({f"{SCRIPTS}/models/{m['method']}.R" for m in config["models"].values()}),
    output:
        session="reports/sessionInfo.txt",
    params:
        settings=settings("models"),
    conda:
        ENV
    log:
        "logs/session_info.log",
    script:
        "session_info.R"


# ------------------------------------------------------------
# Report: HTML summary of the whole analysis (plots/ + results/). Sections of disabled modules
# are left out.
# ------------------------------------------------------------
def report_input(_):
    d = dict(
        samples=rules.prepare.output.samples,
        features=rules.prepare.output.features,
        split=rules.split.output.split,
        top_genes=rules.feature_selection.output.top_genes,
        comparison=rules.compare_models.output.comparison,
        bootstrap=rules.compare_models.output.bootstrap,
        pairwise=rules.compare_models.output.pairwise,
        errors=rules.compare_models.output.errors,
        baselines=rules.baselines.output.baselines,
        baseline_scan=rules.baselines.output.scan,
        top_single=rules.baselines.output.top_single,
        confusion=expand("results/classification/{model}_confusion_matrix.tsv", model=MODELS),
        genes=expand("results/classification/{model}_genes.tsv", model=GENE_MODELS),
        contingency=expand("results/clustering/{method}_contingency.tsv", method=CLUSTERING),
        plots=[
            rules.feature_selection.output.heatmap,
            *expand("plots/classification/{model}_confusion_matrix.png", model=MODELS),
            *expand("plots/classification/{model}_genes.png", model=GENE_MODELS),
            rules.compare_models.output.comparison_plot,
            rules.compare_models.output.roc_plot,
            rules.compare_models.output.calibration_plot,
            rules.compare_models.output.errors_plot,
            *expand("plots/clustering/{method}_clusplot.png", method=CLUSTERING),
        ],
        session=rules.session_info.output.session,
        config=["config.yaml"],
        envs=[f"{SCRIPTS}/envs/ml.yaml", f"{SCRIPTS}/../envs/report.yaml"],
        scripts=[f"{SCRIPTS}/report.py", f"{SCRIPTS}/../html_report.py"],
        code=[
            f"{SCRIPTS}/03_feature_selection.R",
            f"{SCRIPTS}/04_classification.R",
            *sorted({f"{SCRIPTS}/models/{m['method']}.R" for m in config["models"].values()}),
            f"{SCRIPTS}/05_compare_models.R",
            f"{SCRIPTS}/09_baselines.R",
            *([f"{SCRIPTS}/10_design.R"] if enabled("design") else []),
            *([f"{SCRIPTS}/11_repeated_splits.R"] if enabled("repeated_splits") else []),
            *([f"{SCRIPTS}/12_composition.R"] if enabled("composition") else []),
            *([f"{SCRIPTS}/06_clustering.R"] if enabled("clustering") else []),
            *([f"{SCRIPTS}/07_enrichment.R"] if enabled("enrichment") else []),
            *([f"{SCRIPTS}/08_copy_number.R"] if enabled("copy_number") else []),
        ],
    )
    if enabled("enrichment"):
        d["reactome"] = rules.enrichment.output.table
        d["enrichment_sensitivity"] = rules.enrichment.output.summary
        d["plots"] += [rules.enrichment.output.dotplot, rules.enrichment.output.emapplot]
    if enabled("copy_number"):
        d["copy_number"] = rules.copy_number.output.per_sample
        d["plots"] += [rules.copy_number.output.fga_plot]
    if enabled("design"):
        d["design_covariates"] = rules.design.output.covariates
        d["design_mixed"] = rules.design.output.mixed
    if enabled("repeated_splits"):
        d["repeated_per_split"] = rules.repeated_splits.output.per_split
        d["repeated_summary"] = rules.repeated_splits.output.summary
        d["plots"] += [rules.repeated_splits.output.plot]
    if enabled("composition"):
        d["composition_performance"] = rules.composition.output.performance
        d["composition_axes"] = rules.composition.output.axis_summary
        d["plots"] += [rules.composition.output.plot]
    return d


rule report:
    input:
        unpack(report_input),
    output:
        html="reports/report.html",
    params:
        title=f"{config['dataset']}: {config['classes']['positive']} vs. {config['classes']['negative']} classification",
        subtitle=config["title"],
    conda:
        ENV_REPORT
    log:
        "logs/report.log",
    script:
        "report.py"
