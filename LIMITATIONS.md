# Known Limitations

Running log of real, identified limitations in this pipeline. Each entry records
what the limitation is, why it is currently tolerable (if it is), and what would
need to change to remove it. Papers are cited by PMCID where applicable.

- **Section-prefix inheritance can misclassify rows via an unrelated prefix.**
  RESOLVED for classification, but the history matters. On the 947-paper corpus
  the risk was recorded as inert: 313 rows fell back to a prefix, but none were
  testable. Scaling to 9,698 papers made it live — 2,863 rows now fall back, 31
  of them reached the checkable set, and **5 produced false flags**: PMC13069986,
  where the divider `Type of diabetes medication` (matching the generic count word
  "medications") was inherited onto `QUICKI` (~0.32) and `EQ-5D scale score`
  (~0.54), both continuous. Fixed by making the fallback able to EXCLUDE a row
  but never ADMIT one: it may return "continuous", never "integer". Verified after
  the fix: 0 of the 516 checkable rows at v1.0 derive their verdict from prefix text.
  Residual cost: genuine integer subscales such as PMC12538054's
  `SPPB, mean (SD) - Walk (0−4)` are now excluded as "unknown" rather than tested,
  which is the conservative direction.
  *Earlier examples of the same pattern:* PMC13390134 (`ASA, n(%) - BMI`),
  PMC13373745 (`Modified APACHE II score - Mean body mass index, kg/m2`).
  *Code:* `classify_measure()` in `grim_check.py`; prefix construction in
  `extract()` in `extract_tables.py`.
  *Lesson:* a limitation recorded as "inert because nothing testable reaches it"
  is a prediction about corpus scale, not a property of the code. Re-check such
  entries whenever the corpus grows.

- **Publisher-blocked papers return metadata only.** 53 of 1,000 PMC records
  return front matter only, no `<body>`; `open access[filter]` excludes them but
  `free full text[filter]` does not. Verified by re-fetching all 53: every one
  returned 0 body characters and 0 sections, so none were wrongly discarded. The
  refusal appears as an XML comment, not an error, so the response is HTTP 200 and
  well-formed. Retrying never helps.
  *Examples:* all 53 listed in `failed_papers.csv`; PMC13402339 is in the Wiley
  Open Access Collection yet still blocked, so PMC collection membership is not a
  reliable predictor.
  *Code:* `RESTRICTED_MARKER` / `fetch_article_xml()` in `fetch_papers.py`.

- **PubMed's 9,999-record ceiling caps any single harvest.** A single ESearch
  query cannot page past `retstart=9998`; larger harvests need date-window
  slicing. The query used here matches ~171,784 records, so no single run can
  reach more than 6% of them. The script fails fast with an explanation rather
  than dying mid-run, and `--mindate`/`--maxdate` exist to slice the query, but
  nothing automates the slicing.
  *Code:* `PUBMED_RESULT_CAP` and the `--retmax` guard in `fetch_papers.py`.

- **14,233 cells have no group *n*, so the count/percent test cannot run.** They
  are excluded unadjudicated rather than guessed either way, which is the
  conservative choice but leaves the single largest block of undecided data in the
  pipeline. Recovering these sample sizes — many sit in headers the parser did not
  associate with their column — would both enlarge the dataset and make the
  residual prefix-fallback risk above live.
  *Artifacts:* `unverified_cells.csv`.
  *Code:* `REASON_NO_GROUP_N` in `extract_tables.py`.

- **Counts computed against a different denominator survive as means.** e.g.
  `Female, No. (%) 45 (61.64) n=78`, where the paper's percentage uses a
  denominator other than the column header n (45/78 = 57.69%, not 61.64%). The
  arithmetic test compares against the header n, so these fail to match and are
  kept as mean/SD. Off-by magnitude separates them in practice — near misses are
  rounded counts, large misses are genuine continuous variables — but no rule
  currently acts on that.
  *Examples:* PMC13246076 (`Female, No. (%)`); PMC13279985 (`No`, cell `13 (87)`
  with header n=13 but a true denominator of 15).
  *Code:* `is_count_percent()` / `classify_paren()` in `extract_tables.py`.

- **`pmcid + variable + group` is not a unique key: 2,072 rows (4.5%) across 132
  papers.** Section-prefix inheritance reduces this substantially, but papers whose
  tables have no divider rows at all are unreachable by that fix, so variable
  identity is
  genuinely lost — those tables disambiguate by indentation or by putting the
  variable in the column headers instead. Values, group assignment, and n remain
  correct; only the label is ambiguous. Any join or dedup on this key will
  silently collapse distinct measurements.
  *Examples:* PMC13305237 (72 rows; arms in column 0, timepoints as columns),
  PMC13259180 (16 rows; same variable at two timepoints), PMC13355162 (16 rows).
  *Code:* divider handling in `extract()` in `extract_tables.py`.

- **GRIM reaches only 590 of 51,075 rows (1.2%).** The 11.2% flag rate rests on
  that denominator. Baseline tables
  are dominated by continuous measures (age, BMI, height, weight, labs) that GRIM
  cannot evaluate by construction; the test only bites on integer instruments and
  severity scores. Excluded: 27,305 continuous, 15,439 measure type unknown, 6,010
  no sample size, 1,176 no discriminating power (n >= 10^decimals), 530 median/IQR
  rather than mean/SD, 17 likely subscale or per-item averages, 8 means outside
  their instrument's valid range. GRIMMER reaches 476 rows: its ceiling
  depends on the dispersion as well as the sample size, so it is tested directly
  per row rather than derived from a formula.
  Coverage grows by naming more instruments with certainty and by adding tests
  with different reach, not by loosening the classifier.
  *Examples:* the 66 flags span 30 papers; PMC13296589 (7), PMC12961822 (6) and
  PMC12625497 (5) are the largest contributors, so the rate is not driven by any
  single table.
  *Code:* `NAMED_SCORE_RE` and the not-applicable branches in `grim_check.py`.

- **Applicability was audited by hand in v1.5.3; the flags it removed were
  not a rounding of the problem.** The author rated all 107 flags of v1.5.2
  against each paper's own table. 88 are measures that can only take whole
  numbers; 19 (17.8%) should not have been tested, across seven variables:
  Expanded SPPB (4), Modified Falls Efficacy Scale (3), HD sessions per week
  (3), HDF sessions per week (3), Ultrafiltration in litres (3), Cigarettes
  per day (2) and Parity per cluster (1). The three causes were a rate over a
  period, a modified or expanded version of an integer instrument, and a unit
  in the label. Three label rules now veto exactly those cases (`RATE_RE`,
  `VARIANT_RE`, `UNIT_RE` in `grim_check.py`), and none of them removes any of
  the 88. The rules were written from the 19, so the fix is not a measured error rate, and
  it says nothing about whether a flag's sample size is right (see the
  n-verification entry at the end of this file).
  The rater is the tool's author, not an independent party.
  *Examples:* PMC13194877 (`HD sessions per week`, 3 flags), PMC13049596
  (`Expanded SPPB score`, 4), PMC12620591 (`Modified Falls Efficacy Scale`, 3).
  *Code:* the veto block above `_classify` in `grim_check.py`.

- **The subscale exclusion rule applies to flagged and passed rows alike, by design.** 
  When a named instrument's mean falls below its subscale threshold, the
  row is excluded regardless of whether GRIM would have flagged or passed it. This
  is deliberate: a rule that suppressed only flags would be outcome-dependent,
  systematically lowering the flag rate while leaving equally-suspect passing rows
  in the denominator, which would bias the headline figure downward. Of the 12
  rows the rule removed from the checkable set, 6 had been flagged and 6 had
  passed.
  *Illustrative example:* PMC13267419 reported PSQI and ESS means of 1.21–1.93,
  and the rule excluded 8 of its rows: 6 were unreachable, 1 — an ESS value of
  1.93 at n=15 — happened to be reachable and had passed, and 1 was already
  excluded for insufficient precision. If the column is per-item averages, the
  reachable row was reachable by coincidence, not correctness, so excluding it
  with its siblings is the consistent treatment.
  *Note:* the 6 previously-passing rows are 5 in other papers (PMC12607157, four
  arms, means 2.94–3.50; PMC12578800, mean 3.82) plus the PMC13267419 ESS row
  above, so the rule removes correct-looking data as well as bad. That is the
  accepted cost of applying it symmetrically. Across the corpus the rule excluded
  13 rows: 6 flagged, 6 passed, 1 already excluded.
  *Code:* `INSTRUMENT_SPECS` / `range_verdict()` in `grim_check.py`.

- **Median/IQR rows were tested as though they were mean/SD until v1.1.** A label
  such as "PHQ-9 [median (IQR)]" matched the instrument classifier and reached
  the checkable set. Neither test applies to a median, which is an order
  statistic rather than a sum divided by n. Six such rows sat inside the GRIM
  denominator (all passed, so no finding was affected) and one was flagged by
  GRIMMER. A guard now excludes them and logs the reason.
  *Code:* `MEDIAN_RE` in `grim_check.py`.

- **GRIMMER assumes the sample SD (n−1 denominator).** Trials almost always
  report the sample SD, but a paper using the population SD (n denominator)
  would have its rows tested against the wrong ladder. At least one flag —
  MMSE TCG in PMC12815704 — is reachable under the population convention and
  should be treated as unresolved rather than as a finding. The same caveat
  applies to every GRIMMER flag. `audit/sd_check.py` shows the working for any single
  row under both conventions. Accepting a value reachable under either
  denominator, as `grim()` now does for rounding, would remove the assumption
  at some cost in detection.
  *Code:* `grimmer()` in `grimmer_check.py`.

- **GRIMMER had no discriminating-power guard until v1.2.** GRIM excludes rows
  where n >= 10^decimals, since past that every mean is attainable and a pass
  carries no information. GRIMMER needs the same guard, but the spacing of
  attainable SDs depends on the dispersion as well as the sample size and is
  not uniform, so no closed-form threshold is reliable — one tried during
  development disagreed with direct enumeration in both directions. The guard
  now tests the question directly, walking the reported SD's neighbourhood at
  its own precision and excluding the row if every nearby value is attainable.
  1,122 rows were passing vacuously; the corrected figure is 33 of 374 (8.8%),
  not 33 of 1,496 (2.2%). No flag changed, since a flagged row has
  discriminating power by definition.
  *Code:* `has_power()` in `grimmer_check.py`.

- **Duration measurement granularity remains unresolved for two papers.** Duration
  measurement granularity for PMC13250868 (ICU stay) and PMC13318024 (disease
  duration) remains unresolved — supplementary materials that might document this
  exist but require a separate fetch mechanism and file parsers (docx/PDF) outside
  the current pipeline's scope. Treated as an open question for future work, not
  investigated further in v1. Neither paper's body text states whether these were
  recorded in whole or fractional days; both variables are consequently classified
  "unknown" and excluded from the GRIM denominator, so no result currently depends
  on the answer.
  *Examples:* PMC13250868 (`Appendix.docx`, `IANN_A_2685913_SM4813.docx`, no
  descriptive caption); PMC13318024 (`S2 Data — Study protocol`,
  `pone.0352321.s002.pdf`, the more promising of the two).
  *Code:* generic count tier in `INTEGER_RE` in `grim_check.py`, which
  deliberately omits bare "days".
- **Cells holding three values were read as a mean and SD until v1.3.1.** A cell
  like "81.78, 82.84 (12.42)" is mean, median (IQR), not mean (SD), and the
  parser took the last two values — the median as the mean, the IQR as the SD.
  The median/IQR guard did not catch it because the format is declared in the
  column header, not the row label. A comma followed by whitespace now marks a
  value list and the cell is left alone; a thousands separator is never followed
  by a space, so "1,234.5 (56.7)" still parses. 14 papers were affected; the
  rows were dropped rather than re-parsed, since a cell carrying three values
  does not report an SD at all.
- **Count and percentage cells were read as mean and SD when a paper's own
  percentages were wrong, until v1.3.2.** The parser separates "16 (47.1)" into
  count-and-percent or mean-and-SD by checking whether the first value over the
  group size reproduces the second. That check fails open when the paper's
  arithmetic is wrong: in PMC13274040, 21/33 is 63.64% but 61.8% is reported, so
  three categorical rows were kept as mean/SD for one arm and correctly dropped
  for the other. A label declaring "n (%)" now settles it regardless of the
  arithmetic, read from the row's own label so that a categorical section
  heading does not suppress genuine mean/SD rows beneath it. 684 rows were
  affected; none had reached a verdict, because the measure classifier excluded
  them as unknown types.
  *Code:* `COUNT_PERCENT_LABEL_RE` in `extract_tables.py`.
- **1,038 rows carry a format annotation instead of a variable name.** Where a
  table puts the measure in a preceding header row or a merged cell, the row
  label extracted is "Mean (SD)" or similar, with no indication of what was
  measured. The values, groups and sample sizes are correct; only the label is
  uninformative. These rows cannot be classified and so are excluded as unknown
  measure type, and no verdict depends on one. The consequence is for
  comparison against hand extraction: a person reading the same table records
  "Height", so the rows will not match by name even where the numbers agree.
  *Code:* section and label handling in `extract()`.
- **Sample sizes are sometimes inferred rather than read.**
  When a column header states no n, the group total is recovered by inverting a 
  count's own percentage, accepted only if three cells agree or two complementary 
  counts sum to it. This uses the paper's own percentages, and wrong percentages 
  are one of the things CONFIRM looks for, so an inferred n could in principle be 
  wrong. The complementary-sum test rejects the clearest failure: in PMC12988633 
  the control arm reports 6 (0.20) and 24 (0.80) as proportions rather than 
  percentages, which implies n=3000, and the arm is excluded because 6+24 is 30.
  The n a flag uses is this inferred n or the header n, which is
  not necessarily the n the statistic was computed on; see the n-verification
  entry at the end of this file.
    *Code:* `recover_group_n()` in `extract_tables.py`.

- **A dash used as a minus sign was dropped, so negative values were stored as
  positive. Fixed in v1.4.2.** Journals typeset negative numbers
  with a typographic dash — en dash (U+2013), figure dash (U+2012), em dash
  (U+2014) or true minus (U+2212) — rather than the ASCII hyphen the number
  parser recognises. The dash was discarded with the rest of the non-numeric
  text and the magnitude kept, so "−2.07 (0.43)" was stored as mean 2.07.
  In a random sample of 300 fetched papers, 178 cells across 22 papers (7.3%)
  contain such a value; because the sampling digest records only the first data
  cell of each row, this undercounts the true number of affected cells. No
  current flag is known to depend on one: negative means occur almost entirely
  in Z-scores, standard-deviation scores and change-from-baseline values, all
  of which the measure classifier treats as continuous and excludes from GRIM.
  455 values across 100 papers carry their sign from v1.4.2 onward. An analysis
  reading an `extracted_data` file produced before that version still sees the
  wrong sign, so those earlier corpus files should not be used for anything that
  depends on direction.
  *Example:* PMC12819071, "Height SDS, mean (SD), Z", reported −1.64, −2.07 and
  −1.84, all stored positive.
  *Code:* number parsing in `cell_text()` and `parse_mean_sd()` in
  `extract_tables.py`.

- **Tables laid out as side-by-side panels have labels paired with the wrong
  values. Found 2026-11-22, not yet fixed.** Some papers save vertical space by
  running two label/value pairs across one physical row, giving a header like
  "Parameter | Value | Parameter | Value". The extractor treats every row as a
  single label followed by one value per group, so the first panel's label is
  matched against the second panel's number. In PMC13053461 the row "Hb (g/dl)
  | 13.96 ± 1.46 | Total Bilirubin (mg/dL) | 0.41 ± 0.19" was stored twice,
  once correctly and once as Hb = 0.41 ± 0.19. A census of all 9,698 papers
  (`audit/panel_census.py`) finds the layout in 6 of the 7,712 papers with a
  selected baseline table (0.1%), across 65 rows; 91 papers (1.2%) show the
  weaker signature of a repeated column header alone. All 69 rows extracted
  from those 6 papers are excluded from both tests for want of a sample size,
  because a "Parameter | Value" header carries no group n, so the fault cannot
  currently produce a wrong verdict. That is a property of this corpus rather
  than a safeguard: a panel table that did carry group sizes would be scored on
  mispaired values. Unlike the dash problem this
  has no protective classifier behind it, because the value attached to the
  label is a plausible number of the right kind — it simply belongs to a
  different variable. Any GRIM or GRIMMER verdict on such a row is meaningless
  in both directions: a consistent pair can be flagged and an inconsistent one
  can pass.
  *Example:* PMC13053461, Table 1.
  *Code:* row/column handling in `extract()` in `extract_tables.py`.

- **A comma between digits has three incompatible readings. Mostly resolved in
  v1.4.3.** Three conventions collide in one character. "1,234.5" is a thousands
  separator. "53,8" is European decimal notation for 53.8, and "164,14 ± 5,39"
  is 164.14 ± 5.39. "134 (131,135)" is a median with its interquartile range.
  v1.4.2 narrowed the separator rule to require exactly three following digits,
  which resolved 212 rows written as "69(67,71)". v1.4.3 added two further
  rules. A comma followed by one or two digits is not a thousands separator
  under any convention, so the cell is refused rather than read from after the
  comma -- that had turned "18,84 +- 5.51" into a mean of 84, which is wrong and,
  unlike the 18840 an earlier version produced, not obviously wrong. And where
  the first value falls between the two parts of a comma-bearing second value,
  the cell is a median with an interval and is refused: "134 (131,135)" is not
  a standard deviation of 131135. A census of all 9,698 papers found 4,357 cells
  carrying such a comma while parsing as a mean and an SD; most were already
  discarded downstream as counts with percentages or for want of a group n, so
  the net effect was 92 rows and two spurious GRIMMER checks.
  What remains unresolved: a genuine thousands-separated SD that happens to
  bracket its own mean, as in "300 (2,500)", is now refused -- a deliberate and
  rare loss, taken because the cell may equally mean 2 to 500. Where a paper's
  convention cannot be inferred from the cell alone, no rule can recover it.
  *Examples:* PMC13326763 ("53,8 (13.7)", age was stored as 8); PMC12560520
  ("164,14 +- 5,39", height was stored as 14); PMC12487245 ("100(50,100)",
  stored with an SD of 50100).
  *Code:* `NUM`, `COMMA_NOT_THOUSANDS` and `is_interval()` in
  `extract_tables.py`.

- **Verification: the arithmetic is checked against exhaustive enumeration and
  the flagged values against the source XML.** Four tests were added after
  v1.4.1 and all pass on the v1.5.1 corpus. `audit/oracle_check.py` enumerates
  every integer total for GRIM (n = 2..30) and every integer sample for GRIMMER
  (n = 3..6) and asserts that no attainable value is ever rejected: 0 false
  flags. `audit/reverdict2.py` re-decides all 942 checked rows by inverse
  interval arithmetic: 0 disagreements. `audit/row_values4.py` re-reads rows from
  the raw XML with a parser sharing no code with the extractor: all 103 flagged
  rows verified, 0 mismatches, 0 unlocated; and on 400 random ordinary rows, 364
  verified with 2 mismatches, both the comma case above. `audit/sanity_check.py`
  tests for values that cannot be right at all — a negative standard deviation,
  a sample size below one — and reports 0. That last test is the cheapest of the
  four and found what the three agreement tests missed, because a wrong value can
  be re-derived wrongly the same way twice but an impossible one stays
  impossible. Together these bound the arithmetic and the flagged values. They do
  not bound label classification or table-structure decisions, which remain the
  larger uncertainty. They also do not bound whether a flag's sample size is
  the one the paper used; that was audited by hand in v1.5.3 (see the
  n-verification entry at the end of this file).
  *Code:* `audit/oracle_check.py`, `audit/reverdict2.py`,
  `audit/row_values4.py`, `audit/sanity_check.py`.
  Since v1.5.0 there is also a check by code this project did not write.
  `audit/scrutiny_full.R` runs every row that reached a verdict through the
  scrutiny R package, a separate implementation whose GRIMMER follows Allard's
  Analytic-GRIMMER rather than the parity condition used here. It agrees on all
	590 GRIM and all 476 GRIMMER rows under the matched rounding convention. Run
  in both directions rather than on the flagged rows alone, it found six rows
  this pipeline had wrongly passed; see v1.5.1 in `FINDINGS.md`. The earlier
  `audit/scrutiny_check_v2.R` covers only the flagged rows and so tests one
  direction. Both require R and are not part of the pipeline; nothing in
  `requirements.txt` depends on them.

- **An audit script that guesses will accuse the pipeline falsely.** Three
  faults in `row_values2.py` each produced a mismatch report against a value the
  extractor had read correctly: group names compared as unordered token sets, so
  the arm "A-C-B" matched the column "A-B-C" and "Postmeal → Premeal" matched
  its own reverse; a normalised "n = 18" tail left on a header, so exact matching
  never fired; and cell text joined without the space the extractor inserts at a
  line break, so "BRG" above "n = 18" became "BRGn 18", the baseline table went
  unseen, and a later table's numbers were reported in its place. All three erred
  toward accusation rather than omission, which is the dangerous direction for an
  audit tool: a false mismatch is indistinguishable from a discovery until it has
  been investigated, and three of them were. `row_values4.py` matches a column
  only on exact text, scopes the search to the table named in the row's own
  stored caption, and refuses rather than choosing where two columns could answer
  to the same name.
  *Code:* `find_row()` and `flatten()` in `audit/row_values4.py`.

- **A space used as a thousands separator was dropped, so the leading digits
  were lost. Found 2026-11-27, fixed in v1.5.2.** Some journals write twelve
  thousand and ninety as "12 090". The number pattern did not cross the space,
  so it matched from after it and stored 090: in PMC12699672 a mean fluid LDH
  of 12 090 with an SD of 18 241 was stored as a mean of 090.

  A census of all 9,698 papers (`audit/space_census.py`) found 500 such cells
  across 57 papers, of which 485 would store a different value if the run were
  joined. Two readings compete with the separator. A sample size written into
  the cell -- "n = 13 112.2 (32.4)" -- is already read correctly and joining
  would store 13112.2; that accounts for 44 of the 500, and an n before the run
  excludes them. Two groups fused into one cell -- "172.2 +- 9.5 168.9 +- 12.6",
  where the run "5 168" spans the boundary between one group's SD and the next
  group's mean -- is excluded because a true separator never follows a decimal
  point.

  The repair joins what remains: measured against the corpus it fixes 420 cells
  and corrupts 2, both in PMC13074905 ("196.8 +- 42 196.9 +- 86"), where a
  whole-number SD abuts the next group's mean and no decimal point marks the
  boundary. Those two are left alone. The cells are already wrong under the
  fused-cell fault below, and a guard for them would exist for two cells in
  9,698 papers.

  Joining also made some previously refused cells parseable, which needed two
  further guards. "209 (162 251)" is a median with an interquartile range whose
  dash is absent from the XML, not a mean with a separator in its SD; the test
  is whether the mean falls between the two inner numbers, which separates it
  from "182 626 (175 710)", where the joined mean 182626 is not bracketed by
  175 and 710. And a number cannot carry two decimal points, so "46 650.32.3"
  is refused rather than guessed at. That second guard also dropped three
  papers whose only values came from columns fused without separators, which
  had been producing standard deviations like 7.65162.
  *Code:* `join_space_thousands`, `is_space_interval` and `DOUBLE_DECIMAL` in
  `extract_tables.py`.

- **A separator missing from the publisher's own XML cannot be recovered.** In
  PMC13095333 the cell for median reaction time reads "367 (336402)" in the
  source file, while the arm beside it reads "352 (334-401)". The en dash is
  absent from the XML itself rather than dropped in parsing, so the
  interquartile range is unrecoverable and 336402 is what the article supplies.
  Nothing in the pipeline can repair this. It is recorded because such a row
  looks exactly like a parsing fault and is not one, and because the only
  defence available is the one that worked here: the median/IQR label guard
  excluded the row on the strength of its caption, without reference to its
  digits.

- **A flag can depend on a rounding convention the paper never states.
  Narrowed in v1.5.0; not eliminable.** GRIM reconstructs the mean a total would
  produce, which requires assuming how the authors rounded. Until v1.5.0 the
  pipeline accepted half-up and half-even but not half-down, and two flags
  rested entirely on that gap: 9.7 at n = 8 is reachable from 78 if 9.75 was
  rounded half-down, and 9.87 at n = 32 is reachable from 316 if 9.875 was. Both
  are now retracted. All three conventions are accepted, which matches scrutiny's
  permissive default and is the right direction for a trustworthiness check,
  since the cost of a false flag falls on an author who may have done nothing
  wrong.
  What this cannot fix: a paper that truncates rather than rounds, or rounds at
  an intermediate step, may still produce a mean the pipeline calls unreachable.
  Truncation is not among the accepted conventions, and adding it would weaken
  every flag materially, so it has not been. A flag therefore means "not
  reachable under any of three standard rounding conventions", which is a
  narrower claim than "arithmetically impossible" and should be read as such.
    In the v1.5.3 n audit two flagged rows were reachable only if the paper
  truncated: BDCAF 2.06 at n=30 in PMC12873173 (62/30 = 2.0667; the source
  data print 2.07, and the paper rounds elsewhere), and the CGI-S SD 0.43 at
  n=50 in PMC13088220 (the paper's own t-test fixes the sum of squares, which
  gives an SD of 0.4352, printed as 0.43 only if truncated). Two rows is what
  was seen, not evidence of how common truncation is. The cause was unstated
  in both papers.
  *Code:* the mode tuple in `grim()` in `grim_check.py`, mirrored in
  `grimmer_check.py` and `audit/reverdict2.py`.

- **The checkable set misses real integer measures, and the miss rate is
  estimated from samples, not known.** 100 random rows from the 42,841 that
  were excluded as continuous or unknown (before the v1.5.3 name additions)
  were rated by the author: 8 are integer measures the tool should have
  tested (8.0%, 95% CI 4.1-15.0%; 11.0% if three unclear rows are counted). A second sample of 100 rows, drawn after
  the changes from rows not seen before (seed 7311, pool 42,430), contains 1
  (1.0%, 95% CI 0.2-5.4%). The second figure is the fairer one, because the
  instrument names added in v1.5.3 were chosen from the first sample. It is
  also a sample dominated by anthropometrics and laboratory values, so the
  fall from 8% to 1% should not be read as a measured improvement. A further
  three rows in the second sample are open to a different reading (an itch
  numeric rating scale that may be a weekly average, a suicidal ideation score
  whose instrument is unnamed), which would raise it to about 3%.
  *Examples:* the one missed row is `Geriatric Depression Scale (GDS)`,
  mean 5.4, SD 4.0, n 102 (PMC12823385).
  *Code:* `audit/make_miss_sample.py`; ratings in `audit/miss_sample.csv` and
  `audit/miss_sample_v2.csv`.

- **Age is mostly whole years but not always, so it is not tested.** GRIM
  run as if age were an integer on every plain-age row with discriminating
  power (1,592 rows; `audit/age_check.py`) passes 1,382 (86.8%), where chance
  alone would give 40.7%. Solving for the mix, about 78% of these rows behave
  as means of whole-year ages and about 22% as continuous ages, computed from
  dates of birth. The 210 failing rows are therefore mostly continuous ages,
  not errors: testing age by its label would add about 210 flags that are
  nearly all false. Age is left untested for that reason, so the integer
  measures the tool skips include age, which was about 15 of the first
  sample's 100 rows and 21 of the second's. The estimate assumes real
  inconsistencies are rare and that continuous rows pass at the chance rate.
  A paper-level rule (test age only where several age means in one paper all
  pass) could recover the whole-year cases; it is not implemented.
  *Code:* `audit/age_check.py`.

- **A label that says "total score" does not make a measure an integer sum.**
  In the first version of v1.5.3 the generic tier accepted `total score` and
  `test score`. Three of the 22 variables it admitted cannot be sums: the
  Gastrointestinal Symptom Rating Scale total (mean 2.22), the Oxford
  Happiness Questionnaire total (2.24) and the EoG-HSS total (0.39) are item
  averages, and a sum of whole-number item scores cannot be that low. They
  produced 6 flags. Both terms were removed again. Named instruments (STAI,
  CGI-S, ISI, UPDRS, Berg, CASP, BDCAF, CAARS, SVAWS, SDQ, insomnia severity)
  are accepted by name, because their published scoring is known. The name
  list was drawn from the same rows it was then measured on, so it is a
  coverage choice, not evidence of coverage.
  *Code:* `NAMED_SCORE_RE` and `INTEGER_RE` in `grim_check.py`.

- **A standard error was read as a standard deviation.** A table headed
  "mean (SE)" was stored as mean and SD. In PMC12855391 the CGI-S rows
  (mean 3.7, "SD" 0.05, n 181) produced three GRIMMER flags that tested an
  SE as if it were an SD. A label carrying `(SE)`, `SEM` or `standard error`
  is now refused for GRIMMER (`not applicable - SE reported, not SD`); six
  rows were affected, three flagged and three not. GRIM on the same rows is
  unchanged, because the mean is still a mean. The guard works on the label
  only, so a table that states SE in a caption rather than in the row label is
  not caught.
  *Code:* `SE_RE` and `REASON_SE` in `grimmer_check.py`.

- **Every flag rests on a sample size the paper may not have used.** The tool
  tests each mean against the group n in the table header, or an n recovered
  from the paper's percentages. Trials that analyse only participants with
  data (complete case) can have a smaller n behind a statistic than the header
  shows. In v1.5.3 the 15 new flags and 11 older flags in the same papers
  were checked by hand against their papers (26 rows,
  `audit/n_verification.csv`): 4 hold, 9 rest on an n the paper does not
  support, and 13 could not be settled. For 3 of the 9 the true n is unknown,
  so the flag may still hold at it. The 11 older rows are not a sample, so
  they give no rate for the older flags. In PMC12625497 the header gives 189
  and 176, but the supplement shows 61 CGI-S values missing at baseline; only
  arm sizes 160 and 144 reproduce every printed CGI-S mean and SD, and at
  those sizes the flag does not fail. That paper's four BDI-II and MADRS
  flags were in the v1.5.2 results and are invalid as stated (38 and 4 values
  missing). Some papers disagree with themselves, so no single n fits every
  row: PMC13092999 has its CONSORT arms swapped, PMC12961822's tables give
  different n, and PMC13127002's printed total differs from its arms. Rows
  like these end as unresolvable. A flag should not be read as a finding
  until its n has been checked against the paper; the tool prints "n INFERRED"
  for the same reason. Reading per-arm analysed n from flow diagrams and
  supplements is not automated.
  *Examples:* PMC12625497 (BDI-II, MADRS, CGI-S), PMC12548303 (ISI),
  PMC12767112 (CASP).
  *Artifacts:* `audit/n_verification.csv`, `audit/flag_diff_grim_v20_v22.txt`,
  `audit/flag_diff_grimmer_v21_v24.txt`.

- **A named-instrument rule assumes the published scoring, and papers do not
  always follow it.** The acronym CASP is shared by CASP-19, a quality-of-life
  scale, and a stroke scale; the rule cannot tell them apart, and PMC12767112
  uses the stroke scale. The STAI rule assumes a raw sum of 20 items scored
  1-4 (range 20-80), but some papers report standardised or percentile
  scores. In PMC13088220 the printed STAI-state SDs of 25.83 and 24.72 exceed
  the largest SD a raw 20-80 score can have at those means, sqrt((mean - 20) x
  (80 - mean)) = 25.27 and 20.99, so those values are not raw sums. Where a
  paper does not document its scoring, the verdict on its flags is
  unresolvable at best.
  *Examples:* PMC12767112 (CASP), PMC13088220 (STAI state, mean 71.43, SD
  24.72; mean 66.17, SD 25.83).
  *Code:* `NAMED_SCORE_RE` in `grim_check.py`.

- **A sub-header can be attached to rows that are not under it.** In
  PMC13088220 the label "CAARS-O:L (mean +- SD) -" was carried onto BDI-II,
  STAI state, CGI-S, FAST and WHODAS 2.0, although the paper lists each as its
  own row. In PMC12508196 "Comorbidity or primary kidney disease, number" was
  carried onto an ultrafiltration volume in litres. Where the instrument name
  is in the row itself the verdict is unaffected, but the variable name in the
  output is wrong, and a reader matching rows by name will be misled. This is
  the same mechanism as the first entry in this file; its guard stops a prefix
  admitting a row but does not repair the name shown.
  *Examples:* PMC13088220, PMC12508196.
  *Code:* prefix construction in `extract()` in `extract_tables.py`.

- **The three label vetoes were written from the rows they remove.** The
  rate, variant and unit rules were built from the 19 flags that should not
  have been tested and checked against the 88 that stay. They act on every row
  in the corpus, so a measure that carries one of those words but is still a
  whole-number score would also be refused (a modified or expanded version of
  an instrument that sums integers, for example). No rows outside the 107 were
  audited for this, so the size of any such miss is unknown.
  *Code:* `RATE_RE`, `VARIANT_RE` and `UNIT_RE` in `grim_check.py`.