# ============================================================
# SCRIPT 10: how much of the separation is technical?
# The sample id encodes processing covariates. `modules.design.covariates` names each one and
# the 1-based field of the id it sits in, after splitting on `modules.design.separator`. For
# every covariate the script measures
#   - how unbalanced the classes are across its levels,
#   - what a rule that uses the covariate alone reaches on the test set, with no expression
#     value at all: call <negative> when the level held a training <negative> sample,
#   - the ranking AUC of the training positive share of the level,
#   - and what every released model scores on the test samples whose level holds both classes,
#     the subset where the covariate itself cannot separate them.
# Descriptive and additive. It reads the saved predictions, fits nothing, and no model, split
# or setting depends on its outputs. Added on 2026-12-28 after a repository audit (SCI-004,
# DAT-002), which measured the same numbers outside the pipeline.
# ============================================================
source(file.path(snakemake@scriptdir, "00_common.R"))

pos <- cfg$classes$positive
neg <- cfg$classes$negative
dcfg <- cfg$modules$design
sep <- dcfg$separator %||% "-"
covariates <- dcfg$covariates
if (length(covariates) == 0) stop("modules.design.covariates is empty")

samples <- read_samples(inp$samples)
split <- fread(inp$split, colClasses = list(character = "sample_id"))
stopifnot(identical(as.character(samples$sample_id), as.character(split$sample_id)),
          all(split$set %in% c("train", "test")))
samples[, set := split$set]

preds <- rbindlist(lapply(inp$predictions, fread,
                          colClasses = list(character = c("sample_id", "group"))))
stopifnot(all(preds$sample_id %in% samples$sample_id))
models <- unique(preds$model)

train <- samples$set == "train"
test <- !train
is_pos <- as.character(samples$class) == pos

# The level of one covariate, read out of the sample id.
level_of <- function(field) {
  parts <- strsplit(as.character(samples$sample_id), sep, fixed = TRUE)
  v <- vapply(parts, function(p) if (length(p) >= field) p[[field]] else NA_character_, "")
  if (anyNA(v))
    stop("Field ", field, " of the sample id is missing from ", sum(is.na(v)), " samples")
  v
}

balanced_accuracy <- function(called_pos, truth_pos) {
  if (!any(truth_pos) || all(truth_pos)) return(NA_real_)
  (mean(called_pos[truth_pos]) + mean(!called_pos[!truth_pos])) / 2
}

cov_rows <- list()
mixed_rows <- list()

for (name in names(covariates)) {
  ccfg <- covariates[[name]]
  lvl <- level_of(ccfg$field)

  # The covariate used alone, as a classifier. A level that never held a training negative is
  # called positive. Nothing is fitted and no expression value is read.
  negative_levels <- unique(lvl[train & !is_pos])
  call_pos <- !(lvl %in% negative_levels)
  sens <- mean(call_pos[test & is_pos])
  spec <- mean(!call_pos[test & !is_pos])

  # The same covariate as a ranking score: the positive share of its level among training
  # samples. A level unseen in training gets the overall training share.
  share <- tapply(is_pos[train], lvl[train], mean)
  score <- unname(share[lvl])
  score[is.na(score)] <- mean(is_pos[train])

  counts <- table(lvl, factor(ifelse(is_pos, pos, neg), levels = c(neg, pos)))
  mixed_levels <- rownames(counts)[counts[, neg] > 0 & counts[, pos] > 0]
  positive_only <- rownames(counts)[counts[, neg] == 0]
  negative_only <- rownames(counts)[counts[, pos] == 0]

  cov_rows[[name]] <- data.table(
    covariate = name,
    description = ccfg$description %||% NA_character_,
    id_field = ccfg$field,
    levels = nrow(counts),
    levels_mixed = length(mixed_levels),
    levels_positive_only = length(positive_only),
    levels_negative_only = length(negative_only),
    positive_on_positive_only_levels = sum(lvl %in% positive_only & is_pos),
    rule_sensitivity = sens,
    rule_specificity = spec,
    rule_balanced_accuracy = (sens + spec) / 2,
    rule_auc = auc_score(score[test], is_pos[test]),
    test_samples = sum(test))

  # Every released model, scored again on the test samples whose level holds both classes.
  mixed_ids <- samples$sample_id[test & lvl %in% mixed_levels]
  for (m in models) {
    p <- preds[model == m]
    truth <- as.character(p$actual) == pos
    called <- as.character(p$predicted) == pos
    keep <- p$sample_id %in% mixed_ids
    mixed_rows[[paste(name, m)]] <- data.table(
      covariate = name, model = m,
      test_samples = nrow(p),
      balanced_accuracy = balanced_accuracy(called, truth),
      errors = sum(called != truth),
      mixed_levels = length(mixed_levels),
      mixed_samples = sum(keep),
      mixed_positive = sum(keep & truth),
      mixed_negative = sum(keep & !truth),
      mixed_balanced_accuracy = balanced_accuracy(called[keep], truth[keep]),
      mixed_errors = sum(called[keep] != truth[keep]))
  }

  message(name, ": ", nrow(counts), " levels, ", length(mixed_levels), " with both classes; ",
          "rule balanced accuracy ", sprintf("%.3f", (sens + spec) / 2),
          ", AUC ", sprintf("%.3f", auc_score(score[test], is_pos[test])))
}

cov_tab <- rbindlist(cov_rows)
mixed_tab <- rbindlist(mixed_rows)
write_tsv(cov_tab, out$covariates)
write_tsv(mixed_tab, out$mixed)

for (name in unique(mixed_tab$covariate)) {
  r <- mixed_tab[covariate == name & mixed_samples > 0]
  if (nrow(r) == 0) next
  message(name, ": on ", r$mixed_samples[1], " test samples from levels with both classes (",
          r$mixed_positive[1], " ", pos, ", ", r$mixed_negative[1], " ", neg, "), the ",
          nrow(r), " models keep balanced accuracy ",
          sprintf("%.3f", min(r$mixed_balanced_accuracy)), " to ",
          sprintf("%.3f", max(r$mixed_balanced_accuracy)))
}
