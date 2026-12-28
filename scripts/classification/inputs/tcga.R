# ============================================================
# TCGA helpers, shared by inputs/firehose_rsem.R and 08_copy_number.R.
# ============================================================

# TCGA barcode: TCGA-<TSS>-<participant>-<sample type><vial>-...
# Sample-type codes 01-09 are tumors (01 primary, 06 metastatic), 10-19 normals
# (10 blood, 11 solid tissue normal). group = participant (TCGA-<TSS>-<participant>).
tcga_sample_metadata <- function(barcodes, classes) {
  parts <- tstrsplit(barcodes, "-", fixed = TRUE)
  type_code <- as.integer(substr(parts[[4]], 1, 2))
  # TCGA sample-type codes: 1-9 tumour, 10-19 normal, 20-29 control analytes. A control
  # analyte is neither class and must not become Normal, so it gets NA and is dropped by
  # 01_prepare.R with the other unmapped labels.
  data.table(
    sample_id = barcodes,
    group = paste(parts[[1]], parts[[2]], parts[[3]], sep = "-"),
    type_code = type_code,
    class = fcase(
      type_code >= 1 & type_code <= 9, classes$positive,
      type_code >= 10 & type_code <= 19, classes$negative,
      default = NA_character_
    )
  )
}

# Firehose gene ids "FHL1|2273" -> symbol "FHL1", entrez "2273". Unannotated genes
# ("?|100130426") get the Entrez id as their symbol.
firehose_features <- function(ids) {
  symbol <- sub("\\|.*$", "", ids)
  entrez <- sub("^.*\\|", "", ids)
  symbol[symbol == "?"] <- entrez[symbol == "?"]
  data.table(feature_id = ids, symbol = symbol, entrez = entrez)
}
