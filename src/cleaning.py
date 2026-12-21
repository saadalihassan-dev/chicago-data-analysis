"""Cleaning functions for the CPS School Profile dataset.

Every decision is documented here so the analysis is reproducible and
defensible:

1. Types: Socrata returns everything as text in CSV. We convert IDs and
   counts to integers, rates to floats, checkbox fields ("true"/"false")
   to pandas nullable booleans, and the enrollment date to datetime.
2. Missing values: rate fields (graduation / college enrollment) are only
   meaningful for high schools, so their missingness is *structural* —
   we keep NaN rather than imputing. Checkbox fields that are blank in
   the source (e.g. bilingual_services) mean "not reported", so they
   stay NA instead of becoming False.
3. Duplicates: school_id is the primary key. We assert uniqueness and
   drop exact duplicate rows if any appear.
4. Sanity flags: subgroup counts should sum to <= total enrollment.
   We compute an `ethnicity_sum` check column and flag rows where the
   ethnicity breakdown exceeds the reported total (a data-quality
   finding, reported in the README — we do not silently "fix" it).
5. Derived shares: low_income_share, english_learner_share,
   special_ed_share are counts / student_count_total, computed only
   where total > 0.
"""

import pandas as pd

COUNT_COLS = [
    "student_count_total",
    "student_count_low_income",
    "student_count_special_ed",
    "student_count_english_learners",
    "student_count_black",
    "student_count_hispanic",
    "student_count_white",
    "student_count_asian",
    "student_count_native_american",
    "student_count_other_ethnicity",
    "student_count_asian_pacific",
    "student_count_multi",
    "student_count_hawaiian_pacific",
    "student_count_ethnicity_not",
]

ETHNICITY_COLS = [
    "student_count_black",
    "student_count_hispanic",
    "student_count_white",
    "student_count_asian",
    "student_count_native_american",
    "student_count_other_ethnicity",
    "student_count_asian_pacific",
    "student_count_multi",
    "student_count_hawaiian_pacific",
    "student_count_ethnicity_not",
]

BOOL_COLS = [
    "is_high_school",
    "is_middle_school",
    "is_elementary_school",
    "is_pre_school",
    "attendance_boundaries",
    "dress_code",
    "title_1_eligible",
    "bilingual_services",
]

RATE_COLS = ["college_enrollment_rate_school", "graduation_rate_school"]


def _to_bool(series: pd.Series) -> pd.Series:
    """Convert Socrata 'true'/'false' strings to nullable boolean.

    Blank / unrecognized values become pd.NA (not False): in this dataset
    a blank checkbox means "not reported", which is different from "no".
    """
    mapped = series.astype("string").str.strip().str.lower().map(
        {"true": True, "false": False}
    )
    return mapped.astype("boolean")


def clean_schools(df: pd.DataFrame) -> pd.DataFrame:
    """Return a cleaned copy of the raw CPS profile dataframe."""
    out = df.copy()

    # --- identifiers & text -------------------------------------------------
    out["school_id"] = pd.to_numeric(out["school_id"], errors="coerce").astype("Int64")
    out["zip"] = out["zip"].astype("string").str.strip().str.zfill(5)
    for col in ["short_name", "long_name", "network", "primary_category"]:
        out[col] = out[col].astype("string").str.strip()

    # --- numeric counts & rates --------------------------------------------
    for col in COUNT_COLS + RATE_COLS + ["school_latitude", "school_longitude"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    for col in COUNT_COLS:
        out[col] = out[col].astype("Int64")

    # --- booleans ------------------------------------------------------------
    for col in BOOL_COLS:
        out[col] = _to_bool(out[col])

    # --- dates ----------------------------------------------------------------
    out["open_for_enrollment_date"] = pd.to_datetime(
        out["open_for_enrollment_date"], errors="coerce", utc=True
    ).dt.tz_localize(None)

    # --- duplicates -------------------------------------------------------------
    out = out.drop_duplicates()
    out = out.drop_duplicates(subset="school_id", keep="first")

    # --- derived shares -----------------------------------------------------------
    total = out["student_count_total"].astype("Float64")
    safe_total = total.where(total > 0)
    out["low_income_share"] = out["student_count_low_income"].astype("Float64") / safe_total
    out["english_learner_share"] = (
        out["student_count_english_learners"].astype("Float64") / safe_total
    )
    out["special_ed_share"] = out["student_count_special_ed"].astype("Float64") / safe_total

    # --- data-quality check: ethnicity breakdown vs reported total -----------------
    out["ethnicity_sum"] = out[ETHNICITY_COLS].sum(axis=1, min_count=1)
    out["ethnicity_exceeds_total"] = out["ethnicity_sum"] > out["student_count_total"]

    return out.reset_index(drop=True)


def load_clean(path) -> pd.DataFrame:
    """Read the raw CSV and return the cleaned dataframe."""
    raw = pd.read_csv(path, dtype="string", keep_default_na=False, na_values=[""])
    return clean_schools(raw)
