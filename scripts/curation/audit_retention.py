"""Audit linkage retention per evidence row, without deduplicating compounds.

All four dimensions have explicit rollups. Denominators include excluded rows,
and blank query types are labeled as no recorded route. A reason row counts one
nonmatched disposition and reason; its denominator is every input row in the
stratum, and its status denominator is the count with that disposition. Primary
reason contributions use the full primary denominator for each class, even on
group- or route-specific rows.

The first and second configured source labels define positive and negative.
Positive gap values mean higher retention of the first label. Each gap analysis
is an alternative partition of the same primary cohort. Decomposition terms sum
within a partition; partitions and reason contributions must not be added together.
"""

import csv
import logging
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path
from tempfile import NamedTemporaryFile


DIMENSIONS = ("cohort_role", "source_group", "published_class", "query_type")
TOTALS = ("all_cohorts", "all_groups", "all_classes", "all_routes")
MISSING = ("unknown", "unknown", "unknown", "no_recorded_route")
STATUSES = ("matched", "quarantined", "excluded")
REQUIRED_FIELDS = {*DIMENSIONS, "linkage_status", "linkage_reason"}
COMPARISON_FIELDS = ("positive_class", "negative_class", "positive_denominator",
                     "negative_denominator")
RETENTION_FIELDS = (
    "analysis", *DIMENSIONS, "denominator", *STATUSES, "unknown_status",
    "retention_rate", *COMPARISON_FIELDS, "positive_matched", "negative_matched",
    "positive_rate", "negative_rate", "gap_pp", "gap_contribution_pp",
    "within_stratum_pp", "composition_pp", "no_common_support_pp",
)
REASON_FIELDS = (
    *DIMENSIONS, "linkage_status", "linkage_reason", "count", "denominator",
    "status_denominator", "reason_rate", "share_of_status", *COMPARISON_FIELDS,
    "positive_count", "negative_count", "gap_contribution_pp",
)
PARTITIONS = {
    "gap_by_group": (1,),
    "gap_by_route": (3,),
    "gap_by_group_route": (1, 3),
}
PRIMARY = ("primary", *TOTALS[1:])


def read_counts(path):
    cells = defaultdict(Counter)
    input_counts = Counter()
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        fields = reader.fieldnames or []
        if not REQUIRED_FIELDS <= set(fields) or len(fields) != len(set(fields)):
            raise ValueError("Evidence TSV header is missing required fields or has duplicate columns")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Evidence TSV has the wrong number of fields at line {reader.line_num}")
            key = tuple(row[field].strip() or missing for field, missing in zip(DIMENSIONS, MISSING))
            if any(value == total for value, total in zip(key, TOTALS)):
                raise ValueError(f"Evidence TSV uses a reserved rollup label at line {reader.line_num}")
            status = row["linkage_status"].strip() or "unknown"
            reason = row["linkage_reason"].strip() or "unknown"
            cells[key][status, reason] += 1
            input_counts[status, reason] += 1
    if not input_counts:
        raise ValueError("Evidence TSV contains no records")
    return cells, input_counts


def roll_up(cells, input_counts):
    strata = defaultdict(Counter)
    for key, counts in cells.items():
        for margin in product(*zip(key, TOTALS)):
            strata[margin].update(counts)

    # Each choice of retained dimensions is a complete partition of the input.
    partitions = defaultdict(Counter)
    for margin, counts in strata.items():
        mask = tuple(value == total for value, total in zip(margin, TOTALS))
        partitions[mask].update(counts)
    if len(partitions) != 2 ** len(DIMENSIONS) or any(
        counts != input_counts for counts in partitions.values()
    ):
        raise ValueError("Evidence disposition and reason counts do not reconcile across rollups")
    return strata


def status_counts(counts):
    statuses = Counter()
    for (status, _), count in counts.items():
        statuses[status] += count
    return statuses


def ratio(numerator, denominator):
    return Fraction(numerator, denominator) if denominator else None


def decimal(value):
    return "" if value is None else f"{float(value):.10f}"


def class_cells(strata, key, labels):
    return tuple(strata.get((*key[:2], label, key[3]), Counter()) for label in labels)


def comparison(labels, denominators):
    positive, negative = labels
    positive_n, negative_n = denominators
    return dict(positive_class=positive, negative_class=negative,
                positive_denominator=positive_n, negative_denominator=negative_n)


def retention_rows(strata, labels, primary_denominators):
    for key, counts in sorted(strata.items()):
        statuses = status_counts(counts)
        denominator = statuses.total()
        known_statuses = {status: statuses[status] for status in STATUSES}
        yield dict(
            zip(DIMENSIONS, key),
            analysis="retention", denominator=denominator, **known_statuses,
            unknown_status=denominator - sum(known_statuses.values()),
            retention_rate=decimal(ratio(statuses["matched"], denominator)),
        )

    # The class column is a contrast marker on these rows; any other observed
    # classes are counted above but never enter the two-class decomposition.
    can_compare = all(primary_denominators)
    for analysis, dimensions in PARTITIONS.items():
        totals = Counter()
        keys = [
            key for key in sorted(strata)
            if key[0] == PRIMARY[0] and key[2] == TOTALS[2]
            and tuple(i for i in (1, 3) if key[i] != TOTALS[i]) == dimensions
        ]
        for key in [*keys, PRIMARY]:
            positive, negative = map(status_counts, class_cells(strata, key, labels))
            denominators = positive.total(), negative.total()
            if key != PRIMARY and not any(denominators):
                continue
            matched = positive["matched"], negative["matched"]
            positive_rate, negative_rate = map(ratio, matched, denominators)
            gap = positive_rate - negative_rate if all(denominators) else None
            terms = {}
            if can_compare:
                if key == PRIMARY:
                    terms = dict(totals)
                    if terms["gap_contribution_pp"] != gap:
                        raise ValueError(f"Gap contributions do not reconcile for {analysis}")
                else:
                    # Symmetric Kitagawa decomposition: mean weight times the
                    # rate difference, and mean rate times the weight difference.
                    positive_weight, negative_weight = map(ratio, denominators, primary_denominators)
                    contribution = (Fraction(matched[0], primary_denominators[0])
                                    - Fraction(matched[1], primary_denominators[1]))
                    within = mix = unsupported = Fraction(0)
                    if gap is None:
                        # No cross-class rate comparison can be made in this cell.
                        unsupported = contribution
                    else:
                        within = (positive_weight + negative_weight) * gap / 2
                        mix = (positive_rate + negative_rate) * (positive_weight - negative_weight) / 2
                    terms = dict(gap_contribution_pp=contribution, within_stratum_pp=within,
                                 composition_pp=mix, no_common_support_pp=unsupported)
                    if within + mix + unsupported != contribution:
                        raise ValueError(f"Gap terms do not reconcile for {analysis}")
                    totals.update(terms)
            dimensions_out = (key[0], key[1], "class_comparison", key[3])
            yield dict(
                zip(DIMENSIONS, dimensions_out),
                analysis=analysis, **comparison(labels, denominators),
                positive_matched=matched[0], negative_matched=matched[1],
                positive_rate=decimal(positive_rate), negative_rate=decimal(negative_rate),
                gap_pp=decimal(None if gap is None else gap * 100),
                **{field: decimal(value * 100) for field, value in terms.items()},
            )


def reason_rows(strata, labels, primary_denominators):
    positive_n, negative_n = primary_denominators
    for key, counts in sorted(strata.items()):
        statuses = status_counts(counts)
        denominator = statuses.total()
        is_primary_pooled_class = key[0] == PRIMARY[0] and key[2] == TOTALS[2]
        contributions = Fraction(0)
        if is_primary_pooled_class:
            positive, negative = class_cells(strata, key, labels)
        for (status, reason), count in sorted(counts.items()):
            if status == "matched":
                continue
            details = {}
            if is_primary_pooled_class:
                positive_count, negative_count = positive[status, reason], negative[status, reason]
                contribution = None
                if positive_n and negative_n:
                    contribution = Fraction(negative_count, negative_n) - Fraction(positive_count, positive_n)
                    contributions += contribution
                details = dict(
                    **comparison(labels, primary_denominators),
                    positive_count=positive_count, negative_count=negative_count,
                    gap_contribution_pp=decimal(None if contribution is None else contribution * 100),
                )
            yield dict(
                zip(DIMENSIONS, key),
                linkage_status=status, linkage_reason=reason, count=count,
                denominator=denominator, status_denominator=statuses[status],
                reason_rate=decimal(ratio(count, denominator)),
                share_of_status=decimal(ratio(count, statuses[status])), **details,
            )
        if is_primary_pooled_class and positive_n and negative_n:
            positive_loss = positive.total() - status_counts(positive)["matched"]
            negative_loss = negative.total() - status_counts(negative)["matched"]
            if contributions != Fraction(negative_loss, negative_n) - Fraction(positive_loss, positive_n):
                raise ValueError("Primary reason contributions do not reconcile with total nonmatched rows")


def write_tsv(path, fields, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
        staged = Path(stream.name)
    try:
        with staged.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def run(workflow):
    log_path = Path(workflow.log[0])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=log_path, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        labels = workflow.config["source"]["label_values"]
        if (not isinstance(labels, (list, tuple)) or len(labels) != 2
                or any(not isinstance(label, str) or not label.strip() for label in labels)):
            raise ValueError("source.label_values must contain the positive and negative labels in that order")
        labels = tuple(label.strip() for label in labels)
        if labels[0] == labels[1] or {"unknown", TOTALS[2]} & set(labels):
            raise ValueError("The comparison labels must be distinct, known classes")

        cells, counts = read_counts(workflow.input.evidence)
        strata = roll_up(cells, counts)
        primary_denominators = tuple(cell.total() for cell in class_cells(strata, PRIMARY, labels))
        retention = list(retention_rows(strata, labels, primary_denominators))
        reasons = list(reason_rows(strata, labels, primary_denominators))
        write_tsv(workflow.output.retention, RETENTION_FIELDS, retention)
        write_tsv(workflow.output.reasons, REASON_FIELDS, reasons)
        logging.info("Reconciled %d evidence rows across all 16 rollups: %s",
                     counts.total(), dict(sorted(status_counts(counts).items())))
        logging.info("Primary class denominators: %s; wrote %d retention rows and %d reason rows",
                     dict(zip(labels, primary_denominators)), len(retention), len(reasons))
        if not all(primary_denominators):
            logging.info("Primary class gap is undefined because at least one class is absent")
    except Exception:
        logging.exception("Retention audit failed")
        raise


if "snakemake" in globals():
    run(snakemake)
