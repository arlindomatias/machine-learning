# R session of the analysis environment (every package used by the pipeline).
source(file.path(snakemake@scriptdir, "00_common.R"))
suppressPackageStartupMessages({
  library(class); library(randomForest); library(cluster); library(ReactomePA); library(enrichplot)
  # Model packages, so the report records their versions too. Every method file in models/ is a
  # rule input, so adding a method rebuilds this file.
  library(glmnet); library(e1071); library(pamr); library(xgboost)
})
writeLines(gsub(path.expand("~"), "~", capture.output(sessionInfo()), fixed = TRUE), out$session)
