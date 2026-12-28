# ============================================================
# SCRIPT 07 (optional module `enrichment`): Reactome over-representation of the top full-cohort
# features. Uses the Entrez ids in features.csv.
#
# The primary analysis is unchanged: every measured feature with an Entrez id as the universe,
# and the top features of both directions pooled. Two sensitivities are published beside it,
# because the pathway list depends strongly on both choices:
#   - universe: every annotated feature, against features detected in at least
#     `detected_min_fraction` of the samples. Hundreds of features are zero everywhere, and an
#     over-representation test treats them as measurable background.
#   - direction: the pooled set against the up and down features separately. A pooled list
#     cannot say which direction carries the signal.
#
# Config modules.enrichment: organism (ReactomePA: human | rat | mouse | celegans | yeast |
# zebrafish | fly), padj_cutoff, show_category, detected_min_fraction.
# ============================================================
source(file.path(snakemake@scriptdir, "00_common.R"))
suppressPackageStartupMessages({
  library(ReactomePA)
  library(enrichplot)
})

ecfg <- cfg$modules$enrichment
min_fraction <- ecfg$detected_min_fraction %||% 0.2
X <- read_expression(inp$expression)
features <- read_features(inp$features)
top <- fread(inp$top_genes, colClasses = list(character = "entrez"))

annotated <- function(ids) unique(ids[!is.na(ids) & ids != ""])
detected <- colMeans(X > 0) >= min_fraction
stopifnot(identical(colnames(X), as.character(features$feature_id)))

universes <- list(
  all = annotated(features$entrez),
  detected = annotated(features$entrez[detected])
)
sets <- list(
  both = top,
  up = top[log2_fold_change > 0],
  down = top[log2_fold_change < 0]
)
message("Universes: all ", length(universes$all), ", detected in >= ", min_fraction,
        " of samples ", length(universes$detected))
if (length(universes$all) == 0)
  stop("No Entrez ids in features.csv: disable modules.enrichment or annotate the features")

enrich <- function(genes, universe) {
  enrichPathway(gene = genes, universe = universe, organism = ecfg$organism %||% "human",
                pvalueCutoff = ecfg$padj_cutoff, pAdjustMethod = "BH", readable = TRUE)
}
as_table <- function(ora) if (is.null(ora)) data.table() else as.data.table(as.data.frame(ora))

summaries <- list()
variants <- list()
for (universe_name in names(universes)) {
  for (direction in names(sets)) {
    genes <- annotated(sets[[direction]]$entrez)
    result <- as_table(enrich(genes, universes[[universe_name]]))
    message(universe_name, " / ", direction, ": ", length(genes), " features, ",
            nrow(result), " pathways")
    summaries[[length(summaries) + 1]] <- data.table(
      universe = universe_name, direction = direction,
      universe_size = length(universes[[universe_name]]),
      features_tested = length(genes), pathways = nrow(result))
    if (nrow(result))
      variants[[length(variants) + 1]] <- cbind(
        data.table(universe = universe_name, direction = direction), result)
  }
}
write_tsv(rbindlist(summaries), out$summary)
write_tsv(rbindlist(variants, fill = TRUE), out$variants)

# The primary analysis, written and plotted exactly as before.
genes <- annotated(top$entrez)
ora <- enrich(genes, universes$all)
res <- as_table(ora)
write_tsv(res, out$table)
message("Primary (all features, both directions), adjusted p < ", ecfg$padj_cutoff, ": ",
        nrow(res), " pathways")

# <figure name="reactome_dotplot">
if (nrow(res) >= 1) {
  # The default wrap of 30 characters printed the longer pathway names over each other, so
  # about eight of 20 rows could not be read. Wrap wider and give each row more height.
  save_plot(out$dotplot,
            dotplot(ora, showCategory = 20, label_format = 60) + ggtitle("Reactome over-representation"),
            width = 9.5, height = 9)
}
# </figure>

# <figure name="reactome_emapplot">
if (nrow(res) >= 2) {
  ora <- pairwise_termsim(ora)
  save_plot(out$emapplot, emapplot(ora, showCategory = ecfg$show_category), width = 9, height = 9)
}
# </figure>

# Steps without results still create their declared outputs. The placeholder may only claim
# that no pathway was enriched when that is true. A missing file with pathways present means
# the plot failed, and that must stop the rule instead of being published as an empty result.
# One pathway cannot make a term-similarity map, which is a property of the result, not a
# failure, so it gets its own text.
placeholder <- function(path, text) {
  png(path, width = 600, height = 220); plot.new(); text(0.5, 0.5, text); invisible(dev.off())
}
if (!file.exists(out$dotplot)) {
  if (nrow(res) >= 1) stop("The dotplot failed although ", nrow(res), " pathways are enriched")
  placeholder(out$dotplot, "No enriched pathways")
}
if (!file.exists(out$emapplot)) {
  if (nrow(res) >= 2) stop("The enrichment map failed although ", nrow(res), " pathways are enriched")
  placeholder(out$emapplot, if (nrow(res) == 1) "Only one enriched pathway" else "No enriched pathways")
}
