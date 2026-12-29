# ============================================================
# SCRIPT 11: how much of a released number is the split?
# The published comparison rests on one group-level split, so none of its differences has a
# sampling distribution behind it. This repeats the whole thing: for each seed it draws a fresh
# group-level split with `grouped_split()` from 00_common.R, ranks the features on that split's
# training rows, fits every model of `models:` with its released settings and scores that
# split's test rows. Nothing is tuned and nothing is selected.
#
# Descriptive and additive, added on 2026-12-29 after a repository audit (SCI-001 family, the
# "one split only" limitation). A leaf: only the report reads its outputs, so a replicate can
# never retrigger or replace a released model. The released split is not among the replicates
# and keeps every published number.
# ============================================================
source(file.path(snakemake@scriptdir, "00_common.R"))

rcfg <- cfg$modules$repeated_splits
n_splits <- rcfg$n_splits
seeds <- rcfg$seed_start + seq_len(n_splits) - 1L
if (SEED %in% seeds)
  stop("A replicate seed equals the released seed ", SEED, ": replicates must be fresh splits")

X <- read_expression(inp$expression)
samples <- read_samples(inp$samples)
features <- read_features(inp$features)
validate_inputs(X, samples, features)
stopifnot(identical(rownames(X), samples$sample_id))
if ("set" %in% names(samples))
  stop("samples.csv carries a predefined split, so repeated splits are not meaningful here")

methods <- unlist(inp$methods)
names(methods) <- basename(methods)
model_ids <- names(cfg$models)
message(n_splits, " splits x ", length(model_ids), " models")

rows <- list()
for (seed in seeds) {
  set_of <- grouped_split(samples, cfg$split$test_fraction, seed)
  train <- set_of == "train"
  ranking <- bss_wss(X[train, ], samples$class[train])
  y_train <- samples$class[train]
  y_test <- samples$class[!train]

  for (model_id in model_ids) {
    mcfg <- cfg$models[[model_id]]
    genes <- if (identical(mcfg$n_features, "all")) ranking$feature_id
             else head(ranking$feature_id, mcfg$n_features)
    source(methods[[paste0(mcfg$method, ".R")]], local = TRUE)
    set.seed(SEED)       # the model seed stays the released one: only the split moves here
    res <- fit_model(X[train, genes, drop = FALSE], y_train, X[!train, genes, drop = FALSE],
                     mcfg, cfg$classes, groups = samples$group[train])
    pred <- factor(as.character(res$pred), levels = CLASS_LEVELS)
    metrics <- classification_metrics(y_test, pred, as.numeric(res$prob_pos),
                                      eps = cfg$evaluation$log_loss_eps)
    rows[[paste(seed, model_id)]] <- data.table(
      seed = seed, model = model_id, method = mcfg$method,
      test_samples = length(y_test),
      test_positive = sum(y_test == cfg$classes$positive),
      test_negative = sum(y_test == cfg$classes$negative),
      errors = sum(pred != y_test), metrics)
  }
  message("seed ", seed, " done")
}

per_split <- rbindlist(rows)
write_tsv(per_split, out$per_split)

summary <- per_split[, .(
  splits = .N,
  balanced_accuracy_min = min(balanced_accuracy),
  balanced_accuracy_median = median(balanced_accuracy),
  balanced_accuracy_max = max(balanced_accuracy),
  balanced_accuracy_sd = sd(balanced_accuracy),
  errors_min = min(errors), errors_median = median(errors), errors_max = max(errors),
  auc_median = median(auc),
  specificity_median = median(specificity),
  perfect_specificity_splits = sum(specificity == 1)
), by = model][order(-balanced_accuracy_median)]
write_tsv(summary, out$summary)
print(summary)

# Ranking a model first on one split is not a property of the model: this counts how often
# each model reaches the best balanced accuracy of its own split, ties included.
per_split[, best_of_split := balanced_accuracy == max(balanced_accuracy), by = seed]
wins <- per_split[, .(splits_at_the_top = sum(best_of_split)), by = model][order(-splits_at_the_top)]
print(wins)

# <figure name="repeated_splits">
long <- melt(per_split[, .(seed, model, balanced_accuracy)],
             id.vars = c("seed", "model"), variable.name = "metric")
long[, model := factor(model, levels = summary$model)]
p <- ggplot(long, aes(model, value)) +
  geom_boxplot(outlier.shape = NA, fill = "grey92", width = 0.6) +
  geom_jitter(width = 0.15, height = 0, alpha = 0.45, size = 1.1) +
  geom_hline(yintercept = median(long$value), linetype = "dashed", colour = "grey40") +
  coord_flip() +
  labs(
    title = paste0("Balanced accuracy over ", n_splits, " fresh ", GROUP_NAME, "-level splits"),
    subtitle = paste0("One point is one split. The released split is not among them.\n",
                      "Dashed line: median over all splits and models. ",
                      "Models are ordered by their own median."),
    x = NULL, y = "Balanced accuracy on that split's test samples"
  )
save_plot(out$plot, p, width = 8, height = 0.42 * length(model_ids) + 2.2)
# </figure>

message("Replicates written: ", nrow(per_split), " rows over ", n_splits, " splits")
