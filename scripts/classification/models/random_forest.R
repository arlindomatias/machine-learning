# ============================================================
# Method random_forest: randomForest, optionally class-balanced.
# Config: ntree, balanced (each tree is grown on as many positives as negatives, via strata + sampsize).
# Gene weight = permutation importance as importance() returns it, which is scaled by its
# standard error, so it is a z score and not a decrease in accuracy.
# Sourced by 04_classification.R; see that script for the fit_model() contract.
# ============================================================
suppressPackageStartupMessages(library(randomForest))

# <figure name="method_random_forest">
fit_model <- function(X_train, y_train, X_test, mcfg, classes, groups) {
  args <- list(x = X_train, y = y_train, ntree = mcfg$ntree, importance = TRUE)
  if (isTRUE(mcfg$balanced)) {
    n_min <- min(table(y_train))
    args <- c(args, list(strata = y_train, sampsize = c(n_min, n_min)))
  }
  fit <- do.call(randomForest, args)
  # do.call stores the evaluated arguments in fit$call, so printing or saving the model would
  # carry the whole training matrix with it (about 1.5 MB per log).
  fit$call <- quote(randomForest(x = X_train, y = y_train))
  print(fit)
  imp <- importance(fit)
  list(
    fit = fit,
    pred = predict(fit, X_test),
    prob_pos = predict(fit, X_test, type = "prob")[, classes$positive],
    genes = data.table(feature_id = rownames(imp),
                       weight = imp[, "MeanDecreaseAccuracy"],
                       mean_decrease_gini = imp[, "MeanDecreaseGini"]),
    # importance() scales the permutation drop by its standard error unless scale = FALSE, so
    # this column is a z score and not a decrease in accuracy. FIGF, for example, is 11.04 here
    # against a raw drop of 0.013.
    weight_label = "Scaled permutation importance (z)",
    signed = FALSE
  )
}
# </figure>
