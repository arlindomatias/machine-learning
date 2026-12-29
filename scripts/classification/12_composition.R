# ============================================================
# SCRIPT 12: does the separation survive without the composition axis?
# Bulk tissue differs between the classes in what it is made of as well as in cell state, and
# a hand-written adipose marker score alone already reaches a high balanced accuracy here
# (see `results/baselines/`). This removes a composition axis from every feature and refits:
#   1. Each axis of `modules.composition.axes` is scored as the mean z-score of its marker set
#      (`baselines.marker_sets`), standardized with training statistics only.
#   2. Every feature is regressed on that score over the training rows, and the training
#      coefficients residualize training and test alike. Gene means are added back, so only
#      the part of each feature that the axis explains is removed.
#   3. The released pipeline runs on the adjusted matrix: the BSS/WSS ranking is recomputed on
#      the adjusted training rows and all models of `models:` are refitted with their released
#      settings, then scored on the released test rows.
# The `none` variant runs the same code with no adjustment and must return the released
# metrics; the script stops if it does not, which is what makes the comparison meaningful.
#
# Descriptive and additive, added on 2026-12-29 after a repository audit (SCI-005, and the
# composition limitation). A leaf: only the report reads its outputs, nothing is tuned, and the
# released split, models and tables are untouched.
# ============================================================
source(file.path(snakemake@scriptdir, "00_common.R"))

ccfg <- cfg$modules$composition
marker_sets <- cfg$baselines$marker_sets
axes <- unlist(ccfg$axes)
if (!all(axes %in% names(marker_sets)))
  stop("modules.composition.axes names a set absent from baselines.marker_sets: ",
       paste(setdiff(axes, names(marker_sets)), collapse = ", "))

X <- read_expression(inp$expression)
samples <- read_samples(inp$samples)
features <- read_features(inp$features)
split <- fread(inp$split, colClasses = list(character = c("sample_id", "group")))
released <- fread(inp$comparison)
validate_inputs(X, samples, features)
stopifnot(identical(rownames(X), samples$sample_id),
          identical(split$sample_id, samples$sample_id))

methods <- unlist(inp$methods)
names(methods) <- basename(methods)
model_ids <- names(cfg$models)
train <- split$set == "train"
y_train <- samples$class[train]
y_test <- samples$class[!train]
pos <- cfg$classes$positive

# Mean z-score of a marker set. The centre and the spread come from the training rows, so a
# test sample never contributes to the scale it is measured on.
score_of <- function(symbols) {
  ids <- intersect(features[symbol %in% symbols]$feature_id, colnames(X))
  if (!length(ids)) stop("No feature matched the marker set")
  block <- X[, ids, drop = FALSE]
  centre <- colMeans(block[train, , drop = FALSE])
  spread <- apply(block[train, , drop = FALSE], 2, sd)
  spread[spread == 0] <- NA_real_
  list(score = rowMeans(sweep(sweep(block, 2, centre), 2, spread, "/"), na.rm = TRUE),
       features = ids)
}

scored <- lapply(axes, function(axis) score_of(unlist(marker_sets[[axis]])))
names(scored) <- axes
scores <- do.call(cbind, lapply(scored, `[[`, "score"))

# Remove the linear effect of the given axes from every feature, with coefficients fitted on
# the training rows only, and add the gene means back so the matrix stays on its own scale.
adjust <- function(columns) {
  design <- cbind(intercept = 1, scores[, columns, drop = FALSE])
  coefficients <- qr.solve(design[train, , drop = FALSE], X[train, , drop = FALSE])
  adjusted <- X - design %*% coefficients
  sweep(adjusted, 2, coefficients["intercept", ], "+")
}

variants <- c(list(none = character()), setNames(as.list(axes), axes))
if (isTRUE(ccfg$combined) && length(axes) > 1) variants[["all_axes"]] <- axes
message(length(variants), " adjustments x ", length(model_ids), " models")

# The unadjusted run has to return the released numbers. If it does not, every difference below
# would be measuring a change in the code path instead of the effect of the adjustment. Checked
# as soon as the `none` variant finishes, before the adjusted fits cost anything.
check_released <- function(done) {
  check <- merge(done[, .(model, balanced_accuracy, auc)],
                 released[, .(model, released_ba = balanced_accuracy, released_auc = auc)],
                 by = "model")
  if (nrow(check) != length(model_ids) ||
      max(abs(check$balanced_accuracy - check$released_ba)) > 1e-12 ||
      max(abs(check$auc - check$released_auc)) > 1e-12)
    stop("The unadjusted run does not reproduce results/classification/model_comparison.tsv")
  message("Unadjusted run reproduces every released balanced accuracy and AUC")
  setNames(check$released_ba, check$model)
}

rows <- list()
for (variant in names(variants)) {
  columns <- variants[[variant]]
  Xv <- if (!length(columns)) X else adjust(columns)
  ranking <- bss_wss(Xv[train, ], y_train)

  for (model_id in model_ids) {
    mcfg <- cfg$models[[model_id]]
    genes <- if (identical(mcfg$n_features, "all")) ranking$feature_id
             else head(ranking$feature_id, mcfg$n_features)
    source(methods[[paste0(mcfg$method, ".R")]], local = TRUE)
    set.seed(SEED)
    res <- fit_model(Xv[train, genes, drop = FALSE], y_train, Xv[!train, genes, drop = FALSE],
                     mcfg, cfg$classes, groups = samples$group[train])
    pred <- factor(as.character(res$pred), levels = CLASS_LEVELS)
    metrics <- classification_metrics(y_test, pred, as.numeric(res$prob_pos),
                                      eps = cfg$evaluation$log_loss_eps)
    rows[[paste(variant, model_id)]] <- data.table(
      adjustment = variant, axes_removed = length(columns), model = model_id,
      method = mcfg$method, errors = sum(pred != y_test), metrics)
  }
  rm(Xv)
  gc(verbose = FALSE)
  message("adjustment ", variant, " done")
  if (variant == "none") baseline_ba <- check_released(rbindlist(rows))
}

performance <- rbindlist(rows)
performance[, released_balanced_accuracy := baseline_ba[model]]
performance[, change := balanced_accuracy - released_balanced_accuracy]
write_tsv(performance, out$performance)
print(performance[, .(models = .N, median_change = median(change), worst = min(change),
                      best = max(change)), by = adjustment])

# What each axis is, before any model sees it: how far apart the classes are on that score.
axis_rows <- lapply(axes, function(axis) {
  score <- scored[[axis]]$score
  is_pos <- as.character(samples$class) == pos
  pooled <- sqrt((var(score[train & is_pos]) + var(score[train & !is_pos])) / 2)
  data.table(
    axis = axis,
    markers = length(scored[[axis]]$features),
    symbols = paste(sort(features[feature_id %in% scored[[axis]]$features]$symbol), collapse = ", "),
    mean_positive = mean(score[train & is_pos]), mean_negative = mean(score[train & !is_pos]),
    cohens_d = if (pooled > 0) (mean(score[train & is_pos]) - mean(score[train & !is_pos])) / pooled else NA_real_,
    test_auc = auc_score(score[!train], is_pos[!train]))
})
axis_summary <- rbindlist(axis_rows)[order(-abs(cohens_d))]
write_tsv(axis_summary, out$axis_summary)
print(axis_summary[, .(axis, markers, cohens_d, test_auc)])

# <figure name="composition">
order_by <- performance[adjustment == "none"][order(balanced_accuracy)]$model
performance[, model := factor(model, levels = order_by)]
performance[, adjustment := factor(adjustment, levels = names(variants))]
# The released fit is the reference, so it is grey and a triangle while the adjustments keep
# the colour scale. A fit that called every sample positive sits at exactly 0.5 by
# construction, which is the majority rule and not a measured difficulty: it is ringed, because
# an unmarked point there reads as a model that still tried.
performance[, degenerate := specificity == 0]
colours <- c(none = "grey35", scales::hue_pal()(length(variants) - 1L))
names(colours)[-1] <- names(variants)[-1]
p <- ggplot(performance, aes(balanced_accuracy, model, colour = adjustment)) +
  geom_point(data = performance[degenerate == TRUE], size = 4.6, shape = 1, colour = "grey25") +
  geom_point(aes(shape = adjustment == "none"), size = 2.4, alpha = 0.85) +
  scale_shape_manual(values = c(`TRUE` = 17, `FALSE` = 16), guide = "none") +
  scale_colour_manual(values = colours) +
  labs(
    title = "Balanced accuracy after removing a composition axis",
    subtitle = paste0("Grey triangles are the released, unadjusted fits. Every axis is ",
                      "regressed out of all features with\ntraining-set coefficients, and the ",
                      "ranking and the models are refitted on the adjusted data.\nRinged: the ",
                      "fit called every sample ", pos, ", so its 0.5 is the majority rule and ",
                      "not a measured value."),
    x = "Balanced accuracy on the released test samples", y = NULL, colour = "Removed"
  )
save_plot(out$plot, p, width = 9, height = 0.42 * length(model_ids) + 2.6)
# </figure>

message("Composition variants written: ", nrow(performance), " rows over ",
        length(variants), " adjustments")
