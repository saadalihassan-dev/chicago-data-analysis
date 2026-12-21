-- SQL layer for the CPS School Profile analysis.
-- Database: outputs/cps.db (built by src/analysis.py)
-- Tables: schools (one row per school), networks (one row per network)
-- Each query re-answers a pandas question from src/analysis.py.

-- ============================================================
-- Q2 (SQL): low-income / English-learner / special-ed shares by network.
-- Demonstrates: GROUP BY aggregation, computed shares, JOIN to networks.
-- ============================================================
SELECT
    s.network,
    n.network_schools                       AS schools,
    SUM(s.student_count_total)              AS students,
    ROUND(100.0 * SUM(s.student_count_low_income)
          / SUM(s.student_count_total), 1)  AS low_income_pct,
    ROUND(100.0 * SUM(s.student_count_english_learners)
          / SUM(s.student_count_total), 1)  AS english_learner_pct,
    ROUND(100.0 * SUM(s.student_count_special_ed)
          / SUM(s.student_count_total), 1)  AS special_ed_pct
FROM schools AS s
JOIN networks AS n
  ON n.network = s.network
GROUP BY s.network, n.network_schools
ORDER BY low_income_pct DESC;

-- ============================================================
-- Q4 (SQL): ZIP-code concentration with a running cumulative share.
-- Demonstrates: GROUP BY, window function SUM() OVER (ORDER BY ...).
-- ============================================================
WITH by_zip AS (
    SELECT
        zip,
        COUNT(*)                  AS schools,
        SUM(student_count_total)  AS students
    FROM schools
    GROUP BY zip
)
SELECT
    zip,
    schools,
    students,
    ROUND(100.0 * students / SUM(students) OVER (), 2) AS pct_of_district,
    ROUND(100.0 * SUM(students) OVER (ORDER BY students DESC)
          / SUM(students) OVER (), 2)                  AS cumulative_pct
FROM by_zip
ORDER BY students DESC
LIMIT 15;

-- ============================================================
-- Q5 (SQL): rank high schools by graduation rate within their network.
-- Demonstrates: window function RANK() OVER (PARTITION BY ...),
-- WHERE filtering, NULL handling.
-- ============================================================
SELECT
    network,
    short_name,
    student_count_total,
    ROUND(100.0 * student_count_low_income / student_count_total, 1) AS low_income_pct,
    graduation_rate_school,
    college_enrollment_rate_school,
    RANK() OVER (
        PARTITION BY network
        ORDER BY graduation_rate_school DESC
    ) AS grad_rank_in_network
FROM schools
WHERE is_high_school = 1
  AND graduation_rate_school IS NOT NULL
ORDER BY network, grad_rank_in_network;

-- ============================================================
-- Q3 (SQL): median-style outcome comparison across low-income bands.
-- SQLite has no MEDIAN, so we report averages here and compare with
-- the pandas medians in outputs/q3_outcomes_by_income_band.csv.
-- Demonstrates: CASE bucketing, GROUP BY, AVG/COUNT.
-- ============================================================
SELECT
    CASE
        WHEN 1.0 * student_count_low_income / student_count_total <= 0.50 THEN '<50%'
        WHEN 1.0 * student_count_low_income / student_count_total <= 0.70 THEN '50-70%'
        WHEN 1.0 * student_count_low_income / student_count_total <= 0.85 THEN '70-85%'
        ELSE '>85%'
    END AS low_income_band,
    COUNT(*)                                   AS high_schools,
    ROUND(AVG(graduation_rate_school), 1)      AS avg_graduation_rate,
    ROUND(AVG(college_enrollment_rate_school), 1) AS avg_college_enrollment_rate
FROM schools
WHERE is_high_school = 1
  AND graduation_rate_school IS NOT NULL
GROUP BY low_income_band
ORDER BY MIN(1.0 * student_count_low_income / student_count_total);
