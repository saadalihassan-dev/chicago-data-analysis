# LEARN.md — pandas + SQL through this project

This project was built as a structured way to learn pandas and SQL on real
data. This file explains every technique used, in the order it appears, so
you can defend each line in an interview. Work through it with the code
open; re-run each snippet yourself.

## 1. Getting data: APIs over manual downloads

`src/download_data.py` builds a Socrata SODA URL with `$select` (only the
40 columns we need), `$limit`, and `$order`. Why an API instead of a
manual CSV download? Reproducibility: anyone can re-run one script and
get byte-identical input. The committed CSV is a convenience snapshot;
the script is the source of truth.

**Interview angle:** "How do you get data into a project?" → API/scripted
download with column selection, committed snapshot + fetch script,
documented source and retrieval date.

## 2. Cleaning (src/cleaning.py) — the decisions that matter

Socrata CSVs arrive as **all text**. Cleaning is mostly about types and
missing-value semantics:

- `pd.to_numeric(..., errors="coerce")` converts counts/rates; anything
  unparseable becomes NaN instead of crashing.
- Nullable dtypes (`Int64`, `boolean`, `string`) let integers and
  booleans hold missing values. Classic NumPy dtypes can't: `int` has no
  NaN, so pandas historically forced floats. Nullable dtypes are the
  modern answer.
- **Blank ≠ False.** Socrata checkboxes are `"true"`/`"false"` strings;
  a blank `bilingual_services` means *not reported*. Mapping blank →
  `pd.NA` (not `False`) preserves that distinction. This is the single
  most defensible cleaning decision in the project — be ready to explain
  it.
- **Structural missingness.** Graduation rate is missing for elementary
  schools because it doesn't apply to them. Imputing it would fabricate
  data. Rule of thumb: impute only when a value *should* exist; keep NaN
  when the field is not applicable, and say so.
- **Duplicates:** `drop_duplicates()` for exact rows, then
  `drop_duplicates(subset="school_id")` for key duplicates. Always check
  your assumed primary key: `df["school_id"].duplicated().sum()`.
- **Derived columns with guards:** shares divide by
  `total.where(total > 0)` so a zero-enrollment school yields NaN, not
  inf or a crash.
- **Validation, not silent fixing:** `ethnicity_sum` vs
  `student_count_total` is computed and flagged
  (`ethnicity_exceeds_total`). In this dataset all 652 schools reconcile
  exactly — a finding worth reporting.

## 3. pandas essentials used in the analysis

- **Selection:** boolean masks (`df[df["is_high_school"] == True]`),
  `.loc`, column lists. Masks are the workhorse — every filter in
  `analysis.py` is one.
- **groupby + agg:** `df.groupby("network").agg(schools=("school_id",
  "count"), students=("student_count_total", "sum"))`. Named aggregation
  keeps output columns readable. This is SQL's GROUP BY in pandas.
- **Shares done right:** district shares are `sum(subgroup) /
  sum(total)` — *enrollment-weighted*. Averaging per-school percentages
  instead would weight a 100-student school the same as a 4,000-student
  one. Know this distinction cold; interviewers probe it.
- **Binning:** `pd.cut` turns a continuous share into bands. Note the
  default intervals are right-inclusive: (0.5, 0.7]. The SQL version uses
  `<=` to match — an off-by-one-boundary mismatch is a classic
  cross-tool bug (we hit it, fixed it, and the counts now agree).
- **Correlation:** `Series.corr` (Pearson). r = −0.07 for graduation vs
  −0.27 for college enrollment. Pearson measures *linear* association on
  school-level aggregates; report it alongside band medians, and never
  claim causation from it.
- **Cumulative share:** `.cumsum()` on sorted shares answers "how many
  ZIPs hold half the students?" — a concentration question.
- **Dates:** `pd.to_datetime(..., utc=True).dt.tz_localize(None)` parses
  Socrata timestamps into real datetimes so `.dt.year` etc. work.

## 4. SQL essentials (sql/queries.sql)

The cleaned data is loaded into SQLite (`schools` + a `networks` summary
table) so each pandas question can be re-answered in SQL:

- **JOIN:** `schools JOIN networks ON network` attaches network-level
  school counts to each school row. Inner join = only matching rows;
  know LEFT JOIN keeps unmatched left rows with NULLs.
- **GROUP BY + aggregates:** `SUM`, `COUNT`, `AVG`, `ROUND`. The share
  pattern `100.0 * SUM(a) / SUM(b)` — the `100.0` forces float division
  (in some SQL dialects `SUM(a)/SUM(b)` on integers truncates).
- **Window functions:** `SUM(students) OVER (ORDER BY students DESC)`
  gives a running total without collapsing rows; `RANK() OVER (PARTITION
  BY network ORDER BY graduation_rate DESC)` ranks schools *within* each
  network. Windows compute across related rows while keeping every row —
  that's what separates them from GROUP BY.
- **CASE bucketing:** `CASE WHEN share <= 0.5 THEN '<50%' ... END`
  reproduces `pd.cut` in SQL.
- **NULL handling:** `WHERE graduation_rate_school IS NOT NULL` — in SQL,
  `= NULL` never matches; always `IS NULL` / `IS NOT NULL`.

## 5. pandas vs SQL — when each?

- SQL shines at: filtering/aggregating large tables close to the data,
  joins across normalized tables, and being the shared language of
  warehouses. If the data lives in a database and the question is
  "aggregate and filter", start in SQL.
- pandas shines at: iterative exploration, reshaping, statistics,
  plotting, and anything needing Python libraries. It works in memory,
  so it's ideal once the data is extracted to a manageable size.
- This project uses both on purpose: pandas for cleaning/EDA/plots, SQL
  to prove the same answers come out of declarative queries — and to
  catch discrepancies (the band-boundary one) by cross-checking.

## 6. Likely interview questions (with model answers)

**"How do you handle missing data?"**
First ask *why* it's missing. Structural (field doesn't apply — e.g.
graduation rate for elementary schools): keep NaN, exclude from that
analysis, report the count. Not-reported (blank checkbox): keep distinct
from False/0. Missing-at-random in a numeric field I need: consider
median imputation or dropping, and state the choice. Never silently fill
0 — it invents data. In this project: 515/652 missing graduation rates
are structural; bilingual-services blanks stay NA.

**"How would you find and handle duplicates?"**
Check exact duplicates (`duplicated()`), then key duplicates on the
assumed primary key (`duplicated(subset="school_id")`). Decide keep-first
vs keep-last based on which record is authoritative, and verify counts
before/after. Here: 0 duplicate school_ids after cleaning; the test
fixture includes a duplicate to prove the handling.

**"groupby in pandas vs GROUP BY in SQL?"**
Same idea: split rows by key, aggregate each group, combine. pandas
`groupby().agg()` with named aggregation mirrors SQL's
`SELECT key, SUM(x) ... GROUP BY key`. Differences: pandas keeps the
result as a DataFrame you can keep transforming; SQL needs the key in
SELECT and aggregates only. Window functions in SQL ≈ `groupby.transform`
in pandas (compute per-group, keep all rows).

**"Your low-income share: average of school percentages or total/total?"**
Total/total (enrollment-weighted). Averaging percentages weights every
school equally regardless of size, which misstates the student-level
share. District low-income share here is 67.7% weighted; the unweighted
mean of school shares would be a different (and wrong-for-this-question)
number.

**"Correlation −0.07 but band medians differ a lot — contradiction?"**
No. Pearson r measures linear fit across all 137 high schools; the
relationship is nonlinear and confounded by school type (selective,
charter, alternative schools cluster in the >85% band with high
graduation rates). Medians by band show the pattern without assuming
linearity. Both are descriptive; neither is causal.

**"How do you make an analysis reproducible?"**
Scripted download (API + column selection), cleaning decisions in code
with comments, pinned requirements, tests on the cleaning logic,
generated outputs (findings.md is written by the script, never
hand-edited), and a cross-check in a second tool (SQL) to catch bugs.

**"What's a window function? Give an example from this project."**
A function that computes across a set of rows related to the current row
without collapsing them. Example: `RANK() OVER (PARTITION BY network
ORDER BY graduation_rate DESC)` ranks each high school within its own
network; `SUM(students) OVER (ORDER BY students DESC)` builds the
running cumulative enrollment share across ZIP codes.

**"LEFT JOIN vs INNER JOIN?"**
INNER JOIN keeps only rows matching on both sides; LEFT JOIN keeps all
left rows, filling NULLs where the right side has no match. Here the
network join is inner because every school's network exists in the
networks table by construction; if I joined schools to an external
ratings table with incomplete coverage, I'd use LEFT JOIN and then count
the NULLs explicitly.

## 7. What to practice next

1. Re-run the pipeline and change one decision (e.g. treat blank
   checkboxes as False) — watch which findings move. That's sensitivity
   analysis.
2. Add a second year of CPS data (SY2324) and JOIN the two years on
   `school_id` to compute enrollment change — a natural next SQL/pandas
   exercise.
3. Try `df.pivot_table` for category × network enrollment, and the SQL
   equivalent with conditional aggregation (`SUM(CASE WHEN ...)`).
