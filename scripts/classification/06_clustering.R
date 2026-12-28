# ============================================================
# SCRIPT 06: unsupervised clustering of the top full-cohort genes with ONE method
# (Snakemake wildcard `method`: kmeans | pam). Each method writes its own files.
# ============================================================
source(file.path(snakemake@scriptdir, "00_common.R"))
suppressPackageStartupMessages(library(cluster))

method <- snakemake@wildcards$method
ccfg <- cfg$modules$clustering
samples <- read_samples(inp$samples)
top <- fread(inp$top_genes)
X <- scale(read_expression(inp$expression)[, top$feature_id])

set.seed(SEED)
cl <- switch(method,
  kmeans = kmeans(X, centers = ccfg$k, nstart = ccfg$nstart)$cluster,
  pam = pam(X, ccfg$k, cluster.only = TRUE),
  stop("Unknown clustering method: ", method)
)

write_tsv(data.table(method = method, sample_id = samples$sample_id, class = samples$class, cluster = cl),
          out$assignments)
tab <- table(cluster = cl, class = samples$class)
print(tab)
ct <- as.data.table(tab)[, method := method]
setcolorder(ct, "method")
write_tsv(ct, out$contingency)

# <figure name="clusplot">
png(out$clusplot, width = 2400, height = 2400, res = 300)
clusplot(X, cl, color = TRUE, shade = TRUE, labels = 4, lines = 0,
         col.clus = grey.colors(ccfg$k, 0.4, 0.75), col.p = CLASS_COLORS[as.character(samples$class)],
         cex = 0.5, main = sprintf("%s (k = %d), points colored by true class", method, ccfg$k))
# clusplot() encodes the cluster in the point shape, drawing pch 1, 2, ... in the order of
# sort(unique(cl)), and says so nowhere. Cluster numbers carry no meaning across methods, so
# the legend names the majority class of each one: the same triangle means opposite classes in
# kmeans and in pam.
shape_labels <- vapply(sort(unique(cl)), function(k) {
  counts <- tab[as.character(k), ]
  sprintf("cluster %s: %d of %d are %s", k, max(counts), sum(counts), names(counts)[which.max(counts)])
}, character(1))
legend("bottomright", legend = c(names(CLASS_COLORS), shape_labels),
       col = c(CLASS_COLORS, rep("black", length(shape_labels))),
       pch = c(rep(15, length(CLASS_COLORS)), seq_along(shape_labels)),
       title = "Colour: true class    Shape: cluster", title.adj = 0,
       bty = "n", cex = 0.8)
invisible(dev.off())
# </figure>
