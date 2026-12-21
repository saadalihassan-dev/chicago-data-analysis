# Chicago Public Schools — Enrollment & Outcomes Analysis (pandas + SQL)

An end-to-end data analysis of Chicago Public Schools (CPS) school profile
data for school year 2024–25, built to practice production-style data work:
API download → documented cleaning → exploratory analysis in pandas →
the same questions re-answered in SQL → charts → tests.

## Dataset

- **Source:** City of Chicago open data portal —
  [Chicago Public Schools – School Profile Information SY2425](https://data.cityofchicago.org/d/3dhs-m3w4)
  (Socrata dataset `3dhs-m3w4`), fetched via the SODA API.
- **Size:** 652 schools × 40 selected columns (242 KB CSV committed at
  `data/cps_school_profile_sy2425.csv`; `src/download_data.py` re-fetches it).
- **Contents:** enrollment by subgroup (low-income, English learners,
  special education, ethnicity), school category/network/ZIP, graduation
  and college-enrollment rates (high schools), ratings, coordinates.

## Questions & headline findings

All numbers below come from running `src/analysis.py` + `src/run_sql.py`
(full machine-generated version: `outputs/findings.md`).

1. **How are schools and enrollment distributed?** 652 schools enroll
   325,370 students: 471 elementary schools (218,279 students), 173 high
   schools (103,934), 8 middle schools (3,157). Median school size is 401
   students; the largest is Lane Tech HS (4,590). Across 21 networks, the
   Charter network is largest (93 schools, 46,541 students).

   ![Enrollment by category](figures/enrollment_by_category.png)

2. **Who are CPS students?** District-wide, 67.7% of students are
   low-income, 27.3% are English learners, and 16.5% receive special
   education services. Low-income share is highest in the Charter network
   (81.2%); English-learner share peaks in Network 8 (53.2%) and Network 7
   (49.9%) — a clear geographic/language-community pattern.

   ![Low-income share by network](figures/low_income_share_by_network.png)

3. **Does low-income share track high-school outcomes?** Among the 137
   high schools with graduation data, the relationship is weak for
   graduation (Pearson r = −0.07) and moderate for college enrollment
   (r = −0.27). Band medians tell the story better: schools under 50%
   low-income post a 96.2% median graduation rate and 88.5% college
   enrollment, versus 81.8% / 58.5% in the 70–85% band. The >85% band
   (84.9% graduation) sits *above* the 70–85% band — a reminder that
   school-level aggregates mix selective, neighborhood, charter, and
   alternative schools, so band comparisons are descriptive, not causal.

   ![Outcomes by income band](figures/outcomes_by_income_band.png)

4. **Where are students concentrated?** Across 51 ZIP codes, enrollment is
   concentrated: ZIP 60632 alone holds 19,919 students (6.1% of the
   district), and the top 15 ZIPs hold half of all enrollment. The SQL
   version computes this with a running cumulative share
   (`SUM(...) OVER (ORDER BY ...)`).

   ![Enrollment by ZIP](figures/enrollment_by_zip.png)

5. **Ratings:** 648 of 652 schools carry "Inability to Rate" as their
   overall rating in this release (the district was transitioning rating
   systems), so rating-based comparisons are not meaningful here — the
   analysis reports this rather than forcing a conclusion. `rating_status`
   is more informative: 361 schools in Good Standing, 91 Provisional
   Support, 62 Intensive Support.

6. **Data quality:** the ethnicity subgroup counts sum exactly to total
   enrollment in all 652 schools; there are no duplicate `school_id`s.
   Graduation rate is missing for 515 schools — structural missingness
   (only high schools report it; 137 of 176 high schools have it), so it
   is kept as NaN, never imputed. Blank checkbox fields (e.g.
   `bilingual_services`, missing for 240 schools) mean "not reported"
   and are kept distinct from `False`.

## pandas ↔ SQL cross-check

`sql/queries.sql` re-answers Q2–Q5 in SQL against the SQLite database
built by the analysis (`outputs/cps.db`): a JOIN + GROUP BY for network
shares, a window-function cumulative share for ZIP concentration,
`RANK() OVER (PARTITION BY network)` for within-network high-school
rankings, and CASE-bucketed band averages. SQL band counts match pandas
exactly (8 / 19 / 57 / 53); SQL reports means where pandas reports
medians (SQLite has no `MEDIAN`), and the two tell the same story.

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/download_data.py   # fetch data from Socrata (or use committed CSV)
python src/analysis.py        # cleaning + pandas analysis + figures + SQLite DB
python src/run_sql.py         # SQL layer -> outputs/sql_*.csv
pytest                        # 7 cleaning tests
```

## Layout

```
src/download_data.py   Socrata API download (column-selected)
src/cleaning.py        documented cleaning decisions (types, NaN policy, dedup)
src/analysis.py        Q1–Q6 in pandas, figures, SQLite load
src/run_sql.py         executes sql/queries.sql, saves CSVs
sql/queries.sql        Q2–Q5 in SQL (JOIN, GROUP BY, window functions)
tests/test_cleaning.py pytest suite on a hand-built fixture
data/                  committed CSV (re-fetchable)
outputs/               result tables, findings.md, cps.db (regenerated)
figures/               charts
LEARN.md               pandas + SQL walkthrough and interview prep
```

## Limitations

- One school year, school-level aggregates only — no student-level or
  causal claims. Correlations are descriptive.
- "Low-income" and subgroup definitions are CPS's; counts are as reported.
- Graduation/college-enrollment rates exist only for a subset of high
  schools; alternative/selective schools make band comparisons noisy.
