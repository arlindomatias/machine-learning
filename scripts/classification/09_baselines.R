# ============================================================
# SCRIPT 09: descriptive baselines. How much of the separation needs no model at all?
#   - the majority training class, which fixes the floor
#   - the highest-ranked training feature, with one threshold
#   - the single feature with the best training balanced accuracy, over every feature
#   - one mean z-score per marker set in config `baselines.marker_sets`
#   - how many single features reach each threshold in `baselines.scan_thresholds`
# Every baseline chooses its direction and cut on the training rows only, and every number is
# scored on the same test rows as the models. These are descriptive: they were added after the
# models were released, they compete for nothing and they cannot change a published result.
# Metric helpers are in 00_common.R.
# ============================================================
source(file.path(snakemake@scriptdir, "00_common.R"))

pos <- cfg$classes$positive
bcfg <- cfg$baselines

X <- read_expression(inp$expression)
samples <- read_samples(inp$samples)
features <- read_features(inp$features)
split <- fread(inp$split, colClasses = list(character = "sample_id"))
ranking <- fread(inp$ranking, colClasses = list(character = "feature_id"))
validate_inputs(X, samples, features)

stopifnot(identical(rownames(X), as.character(split$sample_id)),
          all(split$set %in% c("train", "test")))
train <- split$set == "train"
is_pos <- as.character(samples$class) == pos
n_test <- sum(!train)

# Sensitivity, specificity and balanced accuracy of a logical call vector.
rates <- function(called, truth) {
  sens <- mean(called[truth]); spec <- mean(!called[!truth])
  list(sensitivity = sens, specificity = spec, balanced_accuracy = (sens + spec) / 2,
       accuracy = mean(called == truth), errors = sum(called != truth))
}

# One feature, one threshold: the cut and the direction that maximize training balanced
# accuracy. Ties between equal values cannot be separated, so only cuts between distinct
# values are considered.
stump <- function(v) {
  o <- order(v[train]); vv <- v[train][o]; yy <- is_pos[train][o]
  below <- (cumsum(!yy) / sum(!yy) + 1 - cumsum(yy) / sum(yy)) / 2
  separable <- c(diff(vv) > 0, FALSE)
  score <- ifelse(separable, pmax(below, 1 - below), -1)
  i <- which.max(score)
  cut <- (vv[i] + vv[i + 1]) / 2
  above_is_positive <- below[i] >= 0.5
  list(called = if (above_is_positive) v > cut else v <= cut,
       train_balanced_accuracy = score[i], cut = cut, above_is_positive = above_is_positive)
}

row_for <- function(id, description, called, n_features, train_ba = NA_real_) {
  r <- rates(called[!train], is_pos[!train])
  data.table(baseline = id, description = description, features = n_features,
             train_balanced_accuracy = train_ba, sensitivity = r$sensitivity,
             specificity = r$specificity, balanced_accuracy = r$balanced_accuracy,
             accuracy = r$accuracy, errors = r$errors, test_samples = n_test)
}

rows <- list()

majority <- names(sort(table(samples$class[train]), decreasing = TRUE))[1]
rows[["majority"]] <- row_for(
  "majority_class", paste0("Call every sample ", majority, ", the majority training class"),
  rep(majority == pos, length(is_pos)), 0L)

# Scan every feature of the training ranking. The ranking is computed on the training rows,
# so using it here leaks nothing from the test rows.
message("Scanning ", nrow(ranking), " features")
scan <- rbindlist(lapply(ranking$feature_id, function(id) {
  m <- stump(X[, id])
  r <- rates(m$called[!train], is_pos[!train])
  data.table(feature_id = id, train_balanced_accuracy = m$train_balanced_accuracy,
             balanced_accuracy = r$balanced_accuracy, errors = r$errors)
}))
scan <- annotate_features(scan, features, all.x = TRUE)

top <- ranking[rank == 1]$feature_id
top_fit <- stump(X[, top])
rows[["top_ranked"]] <- row_for(
  "top_ranked_feature",
  paste0("Highest-ranked training ", cfg$feature_name %||% "feature", " (",
         features[feature_id == top]$symbol, "), one threshold"),
  top_fit$called, 1L, top_fit$train_balanced_accuracy)

best <- scan[which.max(train_balanced_accuracy)]
best_fit <- stump(X[, best$feature_id])
rows[["best_single"]] <- row_for(
  "best_single_feature",
  paste0("Single ", cfg$feature_name %||% "feature", " with the best training balanced accuracy (",
         best$symbol, "), one threshold"),
  best_fit$called, 1L, best_fit$train_balanced_accuracy)

for (set_name in names(bcfg$marker_sets)) {
  symbols <- unlist(bcfg$marker_sets[[set_name]])
  ids <- features[symbol %in% symbols]$feature_id
  if (!length(ids)) {
    message("Marker set ", set_name, ": no feature matched, skipped")
    next
  }
  score <- rowMeans(scale(X[, ids, drop = FALSE]))
  fit <- stump(score)
  rows[[set_name]] <- row_for(
    paste0("marker_score_", set_name),
    paste0("Mean z-score of ", length(ids), " ", set_name, " markers (",
           paste(features[feature_id %in% ids]$symbol, collapse = ", "), "), one threshold"),
    fit$called, length(ids), fit$train_balanced_accuracy)
}

baselines <- rbindlist(rows)
print(baselines)
write_tsv(baselines, out$baselines)

thresholds <- sort(unlist(bcfg$scan_thresholds), decreasing = TRUE)
summary_scan <- data.table(
  threshold = thresholds,
  features_above = vapply(thresholds, function(t) sum(scan$balanced_accuracy > t), integer(1)),
  features_scanned = nrow(scan))
summary_scan[, share_above := features_above / features_scanned]
print(summary_scan)
write_tsv(summary_scan, out$scan)

setorder(scan, -balanced_accuracy)
write_tsv(head(scan, 50)[, .(feature_id, symbol, entrez, train_balanced_accuracy,
                             balanced_accuracy, errors)], out$top_single)
