"""Export the final result tables from the frozen validation and test records."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
from scipy.stats import binomtest  # noqa: E402

from expression_classification.predict import STAGE_MODELS  # noqa: E402
from expression_classification.project import (  # noqa: E402
    load_config,
    project_directory,
    read_manifest,
)


def _records(project: Path, suffix: str) -> dict[str, dict]:
    return {
        stage: json.loads(
            (project / "reports" / f"{stage}_{suffix}.json").read_text(encoding="utf-8")
        )
        for stage in STAGE_MODELS
    }


def _split_summary(manifest: dict, classes: list[str]) -> pd.DataFrame:
    rows = []
    for name in ("train", "validation", "test"):
        partition = manifest["partitions"][name]
        for label in classes:
            rows.append(
                {
                    "partition": name,
                    "class": label,
                    "samples": partition["class_counts"][label],
                }
            )
        rows.append({"partition": name, "class": "all_classes", "samples": partition["count"]})
    return pd.DataFrame(rows)


def _wilson(correct: int, total: int) -> tuple[float, float]:
    """Wilson score interval, which stays inside [0, 1] and is defined at k = n."""
    interval = binomtest(correct, total).proportion_ci(method="wilson")
    return float(interval.low), float(interval.high)


def _model_comparison(tests: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for stage, record in tests.items():
        for model, metrics in record["metrics"].items():
            total = int(record["test_sample_count"])
            correct = sum(metrics["confusion_matrix"][i][i] for i in range(len(metrics["confusion_matrix"])))
            lower, upper = _wilson(correct, total)
            rows.append(
                {
                    "stage": stage,
                    "model": model,
                    "macro_f1": metrics["macro_f1"],
                    "accuracy": metrics["accuracy"],
                    "test_samples": total,
                    "confirmatory": stage == "initial",
                    # Added 2026-12-28 after the audit (SCI-203): a macro F1 on its own hides
                    # that the models are separated by one or two misclassified samples.
                    "errors": total - int(correct),
                    "accuracy_ci_lower": lower,
                    "accuracy_ci_upper": upper,
                }
            )
    return pd.DataFrame(rows)


def _per_class(tests: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for stage, record in tests.items():
        for model, metrics in record["metrics"].items():
            for label, scores in metrics["per_class"].items():
                rows.append(
                    {
                        "stage": stage,
                        "model": model,
                        "class": label,
                        "precision": scores["precision"],
                        "recall": scores["recall"],
                        "f1": scores["f1"],
                        "support": scores["support"],
                    }
                )
    return pd.DataFrame(rows)


def _confusion(tests: dict[str, dict], classes: list[str]) -> pd.DataFrame:
    rows = []
    for stage, record in tests.items():
        for model, metrics in record["metrics"].items():
            for row, true_label in enumerate(classes):
                for column, predicted in enumerate(classes):
                    rows.append(
                        {
                            "stage": stage,
                            "model": model,
                            "true_class": true_label,
                            "predicted_class": predicted,
                            "samples": metrics["confusion_matrix"][row][column],
                        }
                    )
    return pd.DataFrame(rows)


def _candidates(validations: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for stage, record in validations.items():
        for model, entry in record["models"].items():
            for position, candidate in enumerate(entry["candidates"], start=1):
                rows.append(
                    {
                        "stage": stage,
                        "model": model,
                        "position": position,
                        "configuration": json.dumps(candidate["config"], sort_keys=True),
                        "status": candidate["status"],
                        "validation_macro_f1": candidate.get("validation_macro_f1"),
                        "selected": candidate["config"] == entry["selected_config"],
                    }
                )
    return pd.DataFrame(rows)


def _contrast(tests: dict[str, dict]) -> pd.DataFrame:
    contrast = tests["initial"]["primary_contrast"]
    return pd.DataFrame(
        [
            {
                "contrast": "mlp minus logistic",
                "metric": "macro_f1",
                "point_difference": contrast["point_difference"],
                "ci_lower": contrast["ci_lower"],
                "ci_upper": contrast["ci_upper"],
                "n_resamples": contrast["n_resamples"],
                "seed": contrast["seed"],
                "method": contrast["method"],
            }
        ]
    )


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    classes = list(config["dataset"]["classes"])
    manifest = read_manifest(project, config)
    validations = _records(project, "validation")
    tests = _records(project, "test_metrics")

    tables = {
        "split_summary": _split_summary(manifest, classes),
        "validation_candidates": _candidates(validations),
        "model_comparison": _model_comparison(tests),
        "per_class_metrics": _per_class(tests),
        "confusion_matrices": _confusion(tests, classes),
        "primary_contrast": _contrast(tests),
    }
    directory = project / "results"
    directory.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        path = directory / f"{name}.tsv"
        table.to_csv(path, sep="\t", index=False)
        print(f"{path.relative_to(project)}: {len(table)} rows")


if __name__ == "__main__":
    main()
