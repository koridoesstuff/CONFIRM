# Full two-way comparison of CONFIRM against the scrutiny R package.
#
# audit/scrutiny_check_v2.R compares only the rows CONFIRM flags, which tests
# one direction: it can rule out false positives and says nothing about false
# negatives. A row CONFIRM wrongly PASSES is the worse error, because a false
# flag gets investigated and dropped while a missed inconsistency is never
# looked at again.
#
# This runs every row that reached a verdict -- 531 GRIM and 461 GRIMMER -- and
# reports the full 2x2. The cell that matters most is the one this project had
# never tested: rows CONFIRM called consistent that scrutiny calls inconsistent.
#
# Rounding: since v1.5.0 CONFIRM accepts half-up, half-even and half-down. For
# an exact tie, half-even always lands on whichever of half-up or half-down is
# even, so it adds nothing beyond those two, and CONFIRM's set is equivalent to
# scrutiny's "up_or_down". That is the matched comparison and the one to read.
# "up" is reported as well, since a disagreement there is a convention
# difference rather than an error in either implementation.
#
# Run from the repository root:
#   & "C:\Program Files\R\R-4.6.2\bin\Rscript.exe" audit/scrutiny_full.R

user_lib <- Sys.getenv("R_LIBS_USER")
if (nzchar(user_lib)) .libPaths(c(user_lib, .libPaths()))
library(scrutiny)

path <- "audit/checked_for_scrutiny.csv"
if (!file.exists(path)) stop("run from the repository root; ", path, " not found")
checked <- read.csv(path, colClasses = "character")

decimals <- function(s) {
  s <- as.character(s)
  ifelse(grepl("\\.", s), nchar(sub("^[^.]*\\.", "", s)), 0L)
}

cat("scrutiny version:", as.character(packageVersion("scrutiny")), "\n")
cat("rows that reached a verdict:", nrow(checked), "\n\n")

compare <- function(label, rows, run, mode) {
  out <- tryCatch(run(mode), error = function(e) {
    cat("  ", label, "/", mode, "-> ERROR:", conditionMessage(e), "\n"); NULL
  })
  if (is.null(out)) return(invisible(NULL))

  # scrutiny: consistency TRUE means it could reproduce the value.
  scrutiny_bad <- !out$consistency
  confirm_bad  <- rows$confirm == "inconsistent"

  both_ok   <- sum(!scrutiny_bad & !confirm_bad)
  both_bad  <- sum(scrutiny_bad  &  confirm_bad)
  only_conf <- which(confirm_bad & !scrutiny_bad)   # CONFIRM flags, scrutiny doesn't
  only_scru <- which(scrutiny_bad & !confirm_bad)   # scrutiny flags, CONFIRM doesn't

  cat(sprintf("  %-8s rounding=%-12s  agree %d of %d  (%d consistent, %d flagged)\n",
              label, mode, both_ok + both_bad, nrow(rows), both_ok, both_bad))

  if (length(only_conf)) {
    cat(sprintf("     CONFIRM flags, scrutiny does not: %d  (possible FALSE POSITIVE)\n",
                length(only_conf)))
    for (i in only_conf) {
      cat(sprintf("        %-13s %-36s x=%s sd=%s n=%s\n", rows$pmcid[i],
                  substr(rows$variable[i], 1, 36), rows$x[i], rows$sd[i], rows$n[i]))
    }
  }
  if (length(only_scru)) {
    cat(sprintf("     scrutiny flags, CONFIRM does not: %d  (possible FALSE NEGATIVE)\n",
                length(only_scru)))
    for (i in only_scru) {
      cat(sprintf("        %-13s %-36s x=%s sd=%s n=%s\n", rows$pmcid[i],
                  substr(rows$variable[i], 1, 36), rows$x[i], rows$sd[i], rows$n[i]))
    }
  }
  if (!length(only_conf) && !length(only_scru)) cat("     no disagreements\n")
  cat("\n")
  list(only_conf = rows[only_conf, ], only_scru = rows[only_scru, ])
}

g <- checked[checked$test == "GRIM", ]
m <- checked[checked$test == "GRIMMER", ]

g_in <- data.frame(x = as.numeric(g$x), n = as.numeric(g$n),
                   digits_x = decimals(g$x))
m_in <- data.frame(x = as.numeric(m$x), sd = as.numeric(m$sd),
                   n = as.numeric(m$n),
                   digits_x = decimals(m$x), digits_sd = decimals(m$sd))

cat("== GRIM,", nrow(g), "rows\n")
for (mode in c("up_or_down", "up")) {
  compare("GRIM", g, function(md) {
    grim_map(g_in, items_averaged = 1, data_type = "integer", rounding = md)
  }, mode)
}

cat("== GRIMMER,", nrow(m), "rows\n")
for (mode in c("up_or_down", "up")) {
  compare("GRIMMER", m, function(md) {
    grimmer_map(m_in, items_averaged = 1, data_type = "integer",
                sd_meaning = "sd_sample", rounding = md)
  }, mode)
}

cat("==========================================================\n")
cat("Read the rounding=up_or_down lines: since v1.5.0 that is the\n")
cat("convention set CONFIRM implements, so it is the like-for-like\n")
cat("comparison. A FALSE NEGATIVE is the finding to act on -- it means\n")
cat("a row was passed that a second implementation would have flagged.\n")
cat("==========================================================\n")
